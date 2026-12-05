"""Every theme wears the accent colour it is given, and its own one without it."""

import pytest

from infrastructure.common.qt.ui.system_theme import Family, system_theme
from infrastructure.common.qt.ui.theme import (
    LIQUID_GLASS_THEME, SIMPLE_THEME, liquid_glass_theme, simple_theme, theme_named,
)
from domain.appearance.accent import DEFAULT_ACCENT_COLOR
from domain.appearance.theme import LIQUID_GLASS, SIMPLE

RED = "#dc2626"


@pytest.mark.parametrize("theme", [simple_theme(RED), liquid_glass_theme(RED),
                                   system_theme(Family.ADWAITA, RED)])
def test_every_theme_wears_the_given_accent(theme):
    colors = theme.colors
    assert (colors.accent, colors.toggle_on) == (RED, RED)


def test_the_simple_theme_fills_what_is_chosen_with_the_accent():
    colors = simple_theme(RED).colors
    assert (colors.chosen_face, colors.chosen_ink) == (RED, "white")


def test_liquid_glass_tints_what_is_chosen_with_the_accent():
    assert "rgba(220, 38, 38, 130)" in liquid_glass_theme(RED).colors.chosen_face


def test_hovering_lifts_the_accent_towards_white():
    assert simple_theme("#000000").colors.accent_hover == "#333333"


@pytest.mark.parametrize(("theme", "default"), [(SIMPLE_THEME, simple_theme(None)),
                                                (LIQUID_GLASS_THEME, liquid_glass_theme(None))])
def test_without_an_accent_a_theme_keeps_its_own(theme, default):
    assert theme == default


def test_a_theme_named_wears_the_given_accent():
    assert theme_named(LIQUID_GLASS, RED).colors.accent == RED


def test_an_unknown_theme_falls_back_to_simple_with_the_accent():
    assert theme_named("neon", RED) == simple_theme(RED)


def test_the_simple_theme_keeps_its_nord_accent_by_default():
    assert theme_named(SIMPLE).colors.accent == "#88c0d0"


def test_the_default_accent_is_the_simple_themes_own():
    assert simple_theme(DEFAULT_ACCENT_COLOR) == SIMPLE_THEME


def test_other_themes_wear_the_default_accent_too():
    assert liquid_glass_theme(DEFAULT_ACCENT_COLOR).colors.accent == DEFAULT_ACCENT_COLOR
