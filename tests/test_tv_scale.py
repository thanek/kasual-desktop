import pytest

from domain.display.tv_scale import ScreenSize, scale_for, scales_for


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
    assert scale_for(width, height) == scale


def test_a_full_hd_screen_needs_no_scale():
    assert scales_for([ScreenSize("DP-1", 1920, 1080)], {}) == {}


def test_each_screen_gets_its_own_scale():
    screens = [ScreenSize("HDMI-1", 3840, 2160), ScreenSize("DP-1", 2560, 1440)]
    assert scales_for(screens, {}) == {"HDMI-1": 2.0, "DP-1": 1.33}


def test_a_disconnected_television_keeps_its_scale_for_when_it_returns():
    assert scales_for([ScreenSize("DP-1", 1920, 1080)], {"HDMI-1": 2.0}) == {"HDMI-1": 2.0}


def test_a_screen_switched_down_to_full_hd_loses_its_scale():
    assert scales_for([ScreenSize("HDMI-1", 1920, 1080)], {"HDMI-1": 2.0}) == {}
