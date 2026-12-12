"""Short WAV clips decoded into memory once and played as raw PCM through Qt Audio."""

import array
import logging
import wave
from collections.abc import Iterable
from pathlib import Path

from PyQt6.QtCore import QByteArray, QBuffer, QIODevice, QTimer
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


class SoundClips:
    def __init__(self, directory: Path, names: Iterable[str]) -> None:
        self._directory = directory
        self._names = tuple(names)
        self._loaded: dict[str, tuple[QAudioFormat, bytes]] = {}
        self._active: list[tuple[QAudioSink, QBuffer]] = []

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
        buf = QBuffer()
        buf.setData(QByteArray(data))
        buf.open(QIODevice.OpenModeFlag.ReadOnly)
        sink = QAudioSink(fmt)
        self._hold_the_whole_clip_against_gui_thread_stalls(sink, data)
        sink.stateChanged.connect(
            lambda state, played=sink: self._on_state_changed(played, state))
        sink.start(buf)
        self._active.append((sink, buf))

    def silence(self) -> None:
        for sink, _ in self._active:
            sink.reset()
            self._release(sink)

    @staticmethod
    def _hold_the_whole_clip_against_gui_thread_stalls(sink: QAudioSink, data: bytes) -> None:
        sink.setBufferSize(len(data))

    def _on_state_changed(self, sink: QAudioSink, state: QAudio.State) -> None:
        if state is QAudio.State.IdleState:
            self._release(sink)

    def _release(self, sink: QAudioSink) -> None:
        sink.stop()
        # Dropping the last reference inside the sink's own signal would delete it mid-emission.
        QTimer.singleShot(0, lambda: self._forget(sink))

    def _forget(self, sink: QAudioSink) -> None:
        self._active[:] = [(s, b) for s, b in self._active if s is not sink]
