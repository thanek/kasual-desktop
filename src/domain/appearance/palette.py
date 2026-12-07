"""The colours an animated wallpaper glows in, drawn from the colours of a picture or picked one by one."""

import colorsys
from collections.abc import Sequence
from dataclasses import dataclass

Rgb = tuple[int, int, int]

_LIGHT_COUNT = 5
COLOR_COUNT = 1 + _LIGHT_COUNT
_DARKEST_LIGHT = 0.28
_BRIGHTEST_LIGHT = 0.58
_LEAST_SATURATION = 0.45
_GREY = 0.08
_GROUND_LIGHTNESS = 0.06
_GROUND_SATURATION = 0.6


@dataclass(frozen=True)
class Palette:
    ground: Rgb
    lights: tuple[Rgb, ...]

    @property
    def colors(self) -> tuple[Rgb, ...]:
        return self.ground, *self.lights

    def with_color(self, place: int, color: Rgb) -> "Palette":
        colors = list(self.colors)
        colors[place] = color
        return palette_from(colors)


def palette_from(colors: Sequence[Rgb]) -> Palette:
    ground, *lights = colors
    return Palette(ground, tuple(lights))


def to_hex(color: Rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)


def from_hex(text: str) -> Rgb | None:
    digits = text.removeprefix("#")
    if len(digits) != 6:
        return None
    try:
        value = int(digits, 16)
    except ValueError:
        return None
    return value >> 16, (value >> 8) & 0xFF, value & 0xFF


NIGHT_SKY = Palette(ground=(8, 10, 22),
                    lights=((28, 64, 150), (90, 50, 160), (20, 120, 170), (40, 40, 120), (120, 60, 150)))


def palette_of(pixels: Sequence[Rgb]) -> Palette:
    if not pixels:
        return NIGHT_SKY
    boxes = sorted(_cut(list(pixels)), key=len, reverse=True)
    colors = [_average(box) for box in boxes]
    return Palette(ground=_ground(min(colors, key=_lightness)),
                   lights=tuple(_glowing(colors[i % len(colors)]) for i in range(_LIGHT_COUNT)))


def _cut(pixels: list[Rgb]) -> list[list[Rgb]]:
    boxes = [pixels]
    while len(boxes) < _LIGHT_COUNT:
        widest = max(boxes, key=lambda box: _spread(box) * len(box))
        if _spread(widest) == 0:
            break
        boxes.remove(widest)
        channel = max(range(3), key=lambda c: _channel_spread(widest, c))
        middle = (min(p[channel] for p in widest) + max(p[channel] for p in widest)) / 2
        boxes += [[p for p in widest if p[channel] <= middle],
                  [p for p in widest if p[channel] > middle]]
    return boxes


def _spread(box: list[Rgb]) -> int:
    return max(_channel_spread(box, channel) for channel in range(3))


def _channel_spread(box: list[Rgb], channel: int) -> int:
    values = [pixel[channel] for pixel in box]
    return max(values) - min(values)


def _average(box: list[Rgb]) -> Rgb:
    return (round(sum(p[0] for p in box) / len(box)),
            round(sum(p[1] for p in box) / len(box)),
            round(sum(p[2] for p in box) / len(box)))


def _lightness(color: Rgb) -> float:
    return _hls(color)[1]


def _glowing(color: Rgb) -> Rgb:
    hue, lightness, saturation = _hls(color)
    lightness = min(max(lightness, _DARKEST_LIGHT), _BRIGHTEST_LIGHT)
    if saturation > _GREY:
        saturation = max(saturation, _LEAST_SATURATION)
    return _rgb(hue, lightness, saturation)


def _ground(color: Rgb) -> Rgb:
    hue, _lightness, saturation = _hls(color)
    return _rgb(hue, _GROUND_LIGHTNESS, min(saturation, _GROUND_SATURATION))


def _hls(color: Rgb) -> tuple[float, float, float]:
    return colorsys.rgb_to_hls(*(channel / 255 for channel in color))


def _rgb(hue: float, lightness: float, saturation: float) -> Rgb:
    red, green, blue = colorsys.hls_to_rgb(hue, lightness, saturation)
    return round(red * 255), round(green * 255), round(blue * 255)
