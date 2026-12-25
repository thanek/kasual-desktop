"""Short WAV clips decoded into memory once and played as raw PCM through Qt Audio."""

import array
import logging
import wave
from collections.abc import Callable, Iterable
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtMultimedia import QAudio, QAudioFormat, QAudioSink

logger = logging.getLogger(__name__)

_SAMPLE_FORMATS = {
    1: QAudioFormat.SampleFormat.UInt8,
    2: QAudioFormat.SampleFormat.Int16,
    4: QAudioFormat.SampleFormat.Int32,
}
_QT_UNSUPPORTED_24_BIT = 3


def convert_24_to_16(data: bytes) -> bytes:
    out = array.array('h', [0] * (len(data) // 3))
    for i in range(len(out)):
        val24 = int.from_bytes(data[i * 3: i * 3 + 3], 'little', signed=True)
        out[i] = val24 >> 8
    return out.tobytes()


def read_wav(path: Path) -> tuple[QAudioFormat, bytes] | None:
    try:
        with wave.open(str(path)) as wf:
            sample_width = wf.getsampwidth()
            data = wf.readframes(wf.getnframes())
            fmt = QAudioFormat()
            fmt.setSampleRate(wf.getframerate())
            fmt.setChannelCount(wf.getnchannels())
    except Exception:
        logger.exception("Error reading WAV: %s", path)
        return None
    if sample_width == _QT_UNSUPPORTED_24_BIT:
        data = convert_24_to_16(data)
        sample_width = 2
    sample_format = _SAMPLE_FORMATS.get(sample_width)
    if sample_format is None:
        logger.warning("Unsupported sample format (%d B): %s", sample_width, path)
        return None
    fmt.setSampleFormat(sample_format)
    return fmt, data


class _Playback:
    """Hands the sink the whole clip at once: a QIODevice made in Python would have the
    audio thread wait for the GIL while the GUI thread, holding it, waits for the audio thread."""

    def __init__(self, fmt: QAudioFormat, on_played_out: Callable[["_Playback"], None]) -> None:
        self._sink = QAudioSink(fmt)
        self._on_played_out = on_played_out
        self._sounded = False
        self._sink.stateChanged.connect(self._on_state_changed)

    def start(self, data: bytes) -> bool:
        self._sink.setBufferSize(len(data))
        stream = self._sink.start()
        return stream is not None and stream.write(data) == len(data)

    def stop(self) -> None:
        self._sink.stop()

    def discard_the_unplayed(self) -> None:
        self._sink.reset()

    def _on_state_changed(self, state: QAudio.State) -> None:
        if state is QAudio.State.ActiveState:
            self._sounded = True
        elif state is QAudio.State.IdleState and self._sounded:
            self._on_played_out(self)


class SoundClips:
    def __init__(self, directory: Path, names: Iterable[str]) -> None:
        self._directory = directory
        self._names = tuple(names)
        self._loaded: dict[str, tuple[QAudioFormat, bytes]] = {}
        self._active: list[_Playback] = []

    def load(self) -> None:
        for name in self._names:
            path = self._directory / f"{name}.wav"
            if not path.exists():
                logger.warning("No sound file: %s", path)
                continue
            clip = read_wav(path)
            if clip is not None:
                self._loaded[name] = clip
                logger.debug("Loaded sound: %s", name)

    def play(self, name: str) -> None:
        clip = self._loaded.get(name)
        if clip is None:
            logger.warning("Unknown sound or not loaded: %s", name)
            return
        fmt, data = clip
        playback = _Playback(fmt, self._release)
        self._active.append(playback)
        if not playback.start(data):
            logger.warning("The audio output did not take the whole sound: %s", name)

    def silence(self) -> None:
        for playback in self._active:
            playback.discard_the_unplayed()
            self._release(playback)

    def _release(self, playback: _Playback) -> None:
        playback.stop()
        # Dropping the last reference inside the sink's own signal would delete it mid-emission.
        QTimer.singleShot(0, lambda: self._forget(playback))

    def _forget(self, playback: _Playback) -> None:
        self._active[:] = [active for active in self._active if active is not playback]
