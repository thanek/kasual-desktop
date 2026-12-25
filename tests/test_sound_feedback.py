"""Tests for audio/feedback.py (SoundFeedback backend)."""

import struct

import pytest

from PyQt6.QtMultimedia import QAudio

from domain.shared.feedback import Cue
from infrastructure.common.audio import feedback
from kasual_kit import sound_clips
from kasual_kit.sound_clips import convert_24_to_16 as _convert_24_to_16


def _encode_24(val: int) -> bytes:
    return val.to_bytes(3, byteorder='little', signed=True)


def _decode_16(data: bytes) -> int:
    return struct.unpack_from('<h', data)[0]


class TestConvert24To16:
    def test_zero(self):
        assert _convert_24_to_16(_encode_24(0)) == b'\x00\x00'

    def test_positive_max(self):
        # 8388607 >> 8 == 32767
        out = _convert_24_to_16(_encode_24(8_388_607))
        assert _decode_16(out) == 8_388_607 >> 8

    def test_negative_min(self):
        # -8388608 >> 8 == -32768
        out = _convert_24_to_16(_encode_24(-8_388_608))
        assert _decode_16(out) == -8_388_608 >> 8

    def test_output_is_half_the_length(self):
        raw = _encode_24(0) * 8   # 8 samples → 24 bytes
        assert len(_convert_24_to_16(raw)) == 16  # 8 samples → 16 bytes

    def test_multiple_samples(self):
        samples = [0, 8_388_607, -8_388_608, 1024 * 256]
        raw = b"".join(_encode_24(s) for s in samples)
        out = _convert_24_to_16(raw)
        assert len(out) == len(samples) * 2
        for i, s in enumerate(samples):
            got = _decode_16(out[i * 2:])
            assert got == s >> 8

    def test_empty_input(self):
        assert _convert_24_to_16(b"") == b""


class FakeSignal:
    def __init__(self):
        self.handlers = []

    def connect(self, handler):
        self.handlers.append(handler)

    def emit(self, state):
        for handler in self.handlers:
            handler(state)


class FakeStream:
    def __init__(self, sink):
        self._sink = sink

    def write(self, data):
        self._sink.started_bytes = len(data)
        return len(data)


class FakeSink:
    instances: list['FakeSink'] = []

    def __init__(self, _fmt):
        self.buffer_size = None
        self.started_bytes = None
        self.stopped = False
        self.unplayed_discarded = False
        self.stateChanged = FakeSignal()
        FakeSink.instances.append(self)

    def setBufferSize(self, size):
        self.buffer_size = size

    def start(self):
        return FakeStream(self)

    def stop(self):
        self.stopped = True

    def reset(self):
        self.unplayed_discarded = True


class TestPlay:
    @pytest.fixture(autouse=True)
    def silence_sounds(self):
        # Overrides conftest's autouse patch of play(), the method under test.
        yield

    @pytest.fixture
    def sound(self, monkeypatch):
        FakeSink.instances = []
        monkeypatch.setattr(sound_clips, 'QAudioSink', FakeSink)
        played = feedback.SoundFeedback()
        played.init()
        return played

    def test_the_sink_is_sized_to_hold_the_whole_cue(self, sound):
        sound.play(Cue.CURSOR)

        sink, = FakeSink.instances
        assert sink.started_bytes > 0
        assert sink.buffer_size == sink.started_bytes

    def test_a_cue_that_played_out_releases_its_stream(self, sound):
        sound.play(Cue.CURSOR)
        sink, = FakeSink.instances

        sink.stateChanged.emit(QAudio.State.ActiveState)
        sink.stateChanged.emit(QAudio.State.IdleState)

        assert sink.stopped

    def test_a_stream_idle_before_its_first_sample_is_kept(self, sound):
        sound.play(Cue.CURSOR)
        sink, = FakeSink.instances

        sink.stateChanged.emit(QAudio.State.IdleState)

        assert not sink.stopped

    def test_a_cue_still_playing_keeps_its_stream(self, sound):
        sound.play(Cue.CURSOR)
        sink, = FakeSink.instances

        sink.stateChanged.emit(QAudio.State.ActiveState)

        assert not sink.stopped


class TestSilence:
    @pytest.fixture(autouse=True)
    def silence_sounds(self):
        yield

    @pytest.fixture
    def sound(self, monkeypatch, qapp):
        FakeSink.instances = []
        monkeypatch.setattr(sound_clips, 'QAudioSink', FakeSink)
        played = feedback.SoundFeedback()
        played.init()
        return played

    def test_stops_every_playing_cue(self, sound):
        sound.play(Cue.CURSOR)
        sound.play(Cue.SELECT)

        sound.silence()

        assert all(sink.stopped for sink in FakeSink.instances)

    def test_discards_the_unplayed_rest_instead_of_draining_it(self, sound):
        sound.play(Cue.SELECT)

        sound.silence()

        sink, = FakeSink.instances
        assert sink.unplayed_discarded

    def test_releases_the_silenced_streams(self, sound, qapp):
        sound.play(Cue.CURSOR)

        sound.silence()
        qapp.processEvents()

        assert sound._active == []

    def test_a_cue_after_silencing_still_plays(self, sound, qapp):
        sound.play(Cue.CURSOR)
        sound.silence()
        qapp.processEvents()

        sound.play(Cue.SELECT)

        later = FakeSink.instances[-1]
        assert later.started_bytes > 0
        assert not later.stopped
        assert [playback._sink for playback in sound._active] == [later]
