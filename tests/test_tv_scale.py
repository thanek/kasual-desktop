from fractions import Fraction

import pytest

from domain.display.tv_scale import ScreenSize, scale_for, scales_for

_A_THIRD = Fraction(1, 3)


@pytest.mark.parametrize("width, height, scale", [
    (1920, 1080, 1.0),
    (1280, 720, 0.67),
    (3840, 2160, 2.0),
    (2560, 1440, 1.33),
    (3440, 1440, 1.33),
    (2560, 1600, 1.33),
    (7680, 4320, 4.0),
])
def test_a_tile_fills_a_third_of_the_screen_whatever_its_resolution(width, height, scale):
    assert scale_for(width, height, _A_THIRD) == scale


@pytest.mark.parametrize("tile_share, scale", [
    (Fraction(1, 3), 2.0), (Fraction(1, 4), 1.5), (Fraction(1, 5), 1.2)])
def test_a_smaller_share_of_the_height_draws_smaller(tile_share, scale):
    assert scale_for(3840, 2160, tile_share) == scale


def test_a_full_hd_screen_needs_no_scale():
    assert scales_for([ScreenSize("DP-1", 1920, 1080)], {}, _A_THIRD) == {}


def test_each_screen_gets_its_own_scale():
    screens = [ScreenSize("HDMI-1", 3840, 2160), ScreenSize("DP-1", 2560, 1440)]
    assert scales_for(screens, {}, _A_THIRD) == {"HDMI-1": 2.0, "DP-1": 1.33}


def test_a_disconnected_television_keeps_its_scale_for_when_it_returns():
    assert scales_for([ScreenSize("DP-1", 1920, 1080)], {"HDMI-1": 2.0}, _A_THIRD) == {"HDMI-1": 2.0}


def test_a_screen_switched_down_to_full_hd_loses_its_scale():
    assert scales_for([ScreenSize("HDMI-1", 1920, 1080)], {"HDMI-1": 2.0}, _A_THIRD) == {}


def test_an_unscaled_screen_is_told_apart_next_to_a_shrunk_one():
    screens = [ScreenSize("HDMI-1", 1920, 1080), ScreenSize("DP-1", 1280, 720)]
    assert scales_for(screens, {}, _A_THIRD) == {"HDMI-1": 1.0, "DP-1": 0.67}
