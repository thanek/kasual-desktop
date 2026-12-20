"""An animated wallpaper from Kasual Desktop's library, drawn frame by frame and still while paused, its colours and settings changeable while it plays."""

from collections.abc import Callable

from PyQt6.QtCore import QElapsedTimer, QSize, QTimer
from PyQt6.QtGui import QImage, QVector2D, QVector3D

from domain.appearance.animation_tuning import Setting, Tuning
from domain.appearance.palette import Palette, Rgb
from domain.appearance.wallpaper import SETTINGS, AnimatedWallpaper, Animation
from infrastructure.common.qt.ui.shader_canvas import ShaderCanvas, Uniform, shader_canvas
from infrastructure.common.qt.ui.wallpaper_animations import FRAGMENTS

_FRAME_MS = 33


class AnimatedBackdrop:
    def __init__(self, canvas: ShaderCanvas, wallpaper: AnimatedWallpaper, size: Callable[[], QSize],
                 show_frame: Callable[[QImage], None]) -> None:
        self._canvas = canvas
        self._animation = wallpaper.animation
        self._size = size
        self._show_frame = show_frame
        self._seconds = 0.0
        self._clock = QElapsedTimer()
        self._ticks = QTimer()
        self._ticks.setInterval(_FRAME_MS)
        self._ticks.timeout.connect(self._draw)
        self._look(wallpaper)

    @property
    def animation(self) -> Animation:
        return self._animation

    @property
    def playing(self) -> bool:
        return self._ticks.isActive()

    def play(self) -> None:
        if self.playing:
            return
        self._clock.start()
        self._ticks.start()
        self._draw()

    def pause(self) -> None:
        if not self.playing:
            return
        self._advance()
        self._ticks.stop()

    def restyle(self, wallpaper: AnimatedWallpaper) -> None:
        if self.playing:
            self._advance()
        self._look(wallpaper)
        if self.playing:
            self._draw()

    def close(self) -> None:
        self._ticks.stop()
        self._canvas.close()

    def _look(self, wallpaper: AnimatedWallpaper) -> None:
        self._speed = wallpaper.tuning.share(Setting.SPEED)
        self._style = _colors(wallpaper.palette) | _settings(wallpaper.animation, wallpaper.tuning)

    def _advance(self) -> None:
        self._seconds += self._clock.restart() / 1000 * self._speed

    def _draw(self) -> None:
        size = self._size()
        if size.isEmpty():
            return
        self._advance()
        uniforms: dict[str, Uniform] = {"time": self._seconds,
                                        "size": QVector2D(size.width(), size.height())}
        self._show_frame(self._canvas.paint(size, uniforms | self._style))


def animated_backdrop(wallpaper: AnimatedWallpaper, size: Callable[[], QSize],
                      show_frame: Callable[[QImage], None]) -> AnimatedBackdrop | None:
    canvas = shader_canvas(FRAGMENTS[wallpaper.animation])
    if canvas is None:
        return None
    return AnimatedBackdrop(canvas, wallpaper, size, show_frame)


def _colors(palette: Palette) -> dict[str, Uniform]:
    lights = {f"lights[{i}]": _vector(light) for i, light in enumerate(palette.lights)}
    return {"ground": _vector(palette.ground)} | lights


def _settings(animation: Animation, tuning: Tuning) -> dict[str, Uniform]:
    return {f"tuned_{setting}": tuning.share(setting)
            for setting in SETTINGS[animation] if setting is not Setting.SPEED}


def _vector(color: Rgb) -> QVector3D:
    return QVector3D(*(channel / 255 for channel in color))
