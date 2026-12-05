"""The colours an animated wallpaper glows in, drawn from the colours of a picture."""

import colorsys

from domain.appearance.palette import NIGHT_SKY, palette_of

ORANGE = (200, 80, 20)
PURPLE = (60, 20, 90)
BLACK = (5, 5, 5)


def _hls(color):
    return colorsys.rgb_to_hls(*(channel / 255 for channel in color))


def _hue(color):
    return round(_hls(color)[0], 1)


class TestPalette:
    def test_a_picture_without_colours_gives_the_night_sky(self):
        assert palette_of([]) == NIGHT_SKY

    def test_always_offers_five_lights(self):
        assert len(palette_of([ORANGE]).lights) == 5
        assert len(palette_of([ORANGE, PURPLE, BLACK] * 50).lights) == 5

    def test_a_single_colour_lights_every_light(self):
        assert len(set(palette_of([ORANGE] * 100).lights)) == 1

    def test_the_most_common_colour_leads(self):
        lights = palette_of([ORANGE] * 90 + [PURPLE] * 10).lights
        assert _hue(lights[0]) == _hue(ORANGE)

    def test_draws_every_colour_of_the_picture(self):
        lights = palette_of([ORANGE] * 60 + [PURPLE] * 40).lights
        assert {_hue(light) for light in lights} == {_hue(ORANGE), _hue(PURPLE)}

    def test_dark_colours_are_lifted_to_glow(self):
        lightness = _hls(palette_of([PURPLE] * 10).lights[0])[1]
        assert lightness >= 0.27

    def test_grey_stays_grey(self):
        light = palette_of([(120, 120, 120)]).lights[0]
        assert _hls(light)[2] == 0

    def test_the_ground_is_a_deep_shade_of_the_darkest_colour(self):
        ground = palette_of([ORANGE] * 60 + [PURPLE] * 40).ground
        assert _hue(ground) == _hue(PURPLE)
        assert _hls(ground)[1] < 0.1
