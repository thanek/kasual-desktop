"""An animated wallpaper from Kasual Desktop's library, drawn frame by frame and still while paused."""

from collections.abc import Callable

from PyQt6.QtCore import QElapsedTimer, QSize, QTimer
from PyQt6.QtGui import QImage, QVector2D, QVector3D

from domain.appearance.palette import Palette, Rgb
from domain.appearance.wallpaper import AnimatedWallpaper
from infrastructure.common.qt.ui.shader_canvas import ShaderCanvas, Uniform, shader_canvas
from infrastructure.common.qt.ui.wallpaper_animations import FRAGMENTS

_FRAME_MS = 33


class AnimatedBackdrop:
    def __init__(self, canvas: ShaderCanvas, palette: Palette, size: Callable[[], QSize],
                 show_frame: Callable[[QImage], None]) -> None:
        self._canvas = canvas
        self._colors = _colors(palette)
        self._size = size
        self._show_frame = show_frame
        self._played_ms = 0
        self._clock = QElapsedTimer()
        self._ticks = QTimer()
        self._ticks.setInterval(_FRAME_MS)
        self._ticks.timeout.connect(self._draw)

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
        self._played_ms += self._clock.elapsed()
        self._ticks.stop()

    def close(self) -> None:
        self._ticks.stop()
        self._canvas.close()

    def _draw(self) -> None:
        size = self._size()
        if size.isEmpty():
            return
        seconds = (self._played_ms + self._clock.elapsed()) / 1000
        uniforms: dict[str, Uniform] = {"time": seconds,
                                        "size": QVector2D(size.width(), size.height())}
        self._show_frame(self._canvas.paint(size, uniforms | self._colors))


def animated_backdrop(wallpaper: AnimatedWallpaper, size: Callable[[], QSize],
                      show_frame: Callable[[QImage], None]) -> AnimatedBackdrop | None:
    canvas = shader_canvas(FRAGMENTS[wallpaper.animation])
    if canvas is None:
        return None
    return AnimatedBackdrop(canvas, wallpaper.palette, size, show_frame)


def _colors(palette: Palette) -> dict[str, Uniform]:
    lights = {f"lights[{i}]": _vector(light) for i, light in enumerate(palette.lights)}
    return {"ground": _vector(palette.ground)} | lights


def _vector(color: Rgb) -> QVector3D:
    return QVector3D(*(channel / 255 for channel in color))
