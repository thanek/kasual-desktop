"""Kasual Desktop's background sound: looped, and faded in and out as the desktop comes to the front and leaves it."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from PyQt6.QtCore import QEasingCurve, QObject, QUrl, QVariantAnimation
from PyQt6.QtMultimedia import QAudio, QAudioOutput, QMediaDevices, QMediaPlayer

from domain.audio.background_sound import FULL_VOLUME, HeardSound

logger = logging.getLogger(__name__)

_MUTE = 0.0
_LOUD = 1.0


@dataclass(frozen=True)
class _Fade:
    full_ms: int
    curve: QEasingCurve.Type


_BRISK = _Fade(1200, QEasingCurve.Type.Linear)
_GENTLE = _Fade(4000, QEasingCurve.Type.InQuad)


class BackgroundSoundPlayer(QObject):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._output = QAudioOutput(self)
        self._devices = QMediaDevices(self)
        self._devices.audioOutputsChanged.connect(self._follow_system_output)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._output)
        self._player.setLoops(QMediaPlayer.Loops.Infinite)
        self._player.errorOccurred.connect(self._log_error)
        self._fade = QVariantAnimation(self)
        self._fade.valueChanged.connect(self._set_level)
        self._fade.finished.connect(self._after_fade)
        self._then: Callable[[], None] | None = None
        self._level = _MUTE
        self._loudness = _MUTE
        self._loaded: str | None = None
        self._wanted: str | None = None
        self._in_front = False

    def hear(self, sound: HeardSound) -> None:
        self._loudness = QAudio.convertVolume(
            sound.volume / FULL_VOLUME, QAudio.VolumeScale.LogarithmicVolumeScale,
            QAudio.VolumeScale.LinearVolumeScale)
        self._apply_level()
        self._wanted = sound.path
        self._settle()

    def play(self) -> None:
        if self._in_front:
            return
        self._in_front = True
        self._settle(rise=_GENTLE)

    def pause(self) -> None:
        self._in_front = False
        self._settle()

    def _settle(self, rise: _Fade = _BRISK) -> None:
        if self._loaded != self._wanted:
            if self._player.isPlaying() and self._level > _MUTE:
                self._fade_to(_MUTE, _BRISK, then=partial(self._settle, rise))
                return
            self._load(self._wanted)
        if self._in_front and self._loaded is not None:
            self._player.play()
            self._fade_to(_LOUD, rise)
        else:
            self._fade_to(_MUTE, _BRISK, then=self._player.pause)

    def _load(self, path: str | None) -> None:
        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(path) if path is not None else QUrl())
        self._loaded = path

    def _fade_to(self, level: float, fade: _Fade,
                 then: Callable[[], None] | None = None) -> None:
        self._fade.stop()
        self._then = then
        if self._level == level:
            self._after_fade()
            return
        start = self._level
        self._fade.setDuration(round(abs(level - start) * fade.full_ms))
        self._fade.setEasingCurve(fade.curve)
        self._fade.setStartValue(start)
        self._fade.setEndValue(level)
        self._fade.start()

    def _after_fade(self) -> None:
        then, self._then = self._then, None
        if then is not None:
            then()

    def _set_level(self, level: float) -> None:
        self._level = level
        self._apply_level()

    def _apply_level(self) -> None:
        self._output.setVolume(self._loudness * self._level)

    def _follow_system_output(self) -> None:
        self._output.setDevice(QMediaDevices.defaultAudioOutput())

    def _log_error(self, _error: QMediaPlayer.Error, message: str) -> None:
        logger.warning("Background sound %s cannot play: %s", self._loaded, message)
