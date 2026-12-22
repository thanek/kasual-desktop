from unittest.mock import patch

import pytest

from infrastructure.common.qt.ui.top_surface import home_chrome_edge_margin

_SCALE = "infrastructure.common.qt.ui.top_surface.kasual_desktop_scale_on"


@pytest.mark.parametrize(("scale", "margin"), [(1.0, 32), (2.0, 16), (1.33, 25), (0.8, 40)])
def test_the_home_chrome_clears_the_tallest_desktop_bar_in_the_desktops_pixels(scale, margin):
    with patch(_SCALE, return_value=scale):
        assert home_chrome_edge_margin() == margin


def test_the_margin_follows_the_scale_of_the_screen_it_is_asked_about():
    screen = object()
    with patch(_SCALE, side_effect=lambda asked: 2.0 if asked is screen else 1.0):
        assert home_chrome_edge_margin(screen) == 16
