"""Tests for the System theme, Kasual Desktop in its desktop environment's colours and shapes."""

from unittest.mock import MagicMock

import pytest

from domain.appearance.theme import SYSTEM
from infrastructure.common.qt.ui.system_theme import Family, system_theme
from infrastructure.linux.appearance_portal import PortalAppearance, accent_from
from infrastructure.linux.backend import backend_for
from infrastructure.linux.compositor import Compositor


@pytest.mark.parametrize("family", list(Family))
def test_every_family_wears_the_accent_the_desktop_chose(family):
    theme = system_theme(family, "#3a944a")
    assert (theme.id, theme.colors.accent, theme.colors.chosen_face, theme.colors.toggle_on) == (
        SYSTEM, "#3a944a", "#3a944a", "#3a944a")


def test_without_a_desktop_accent_the_family_keeps_its_own():
    assert system_theme(Family.BREEZE, None).colors.accent == "#3daee9"


def test_hovering_lifts_the_accent_towards_white():
    assert system_theme(Family.ADWAITA, "#000000").colors.accent_hover == "#333333"


@pytest.mark.parametrize(("accent", "ink"), [("#3584e4", "white"), ("#f7e062", "black")])
def test_text_on_the_accent_stays_readable(accent, ink):
    assert system_theme(Family.ADWAITA, accent).colors.chosen_ink == ink


def test_the_system_theme_has_no_glass():
    assert system_theme(Family.COSMIC, None).glass is None


@pytest.mark.parametrize(("compositor", "family"), [
    (Compositor.GNOME, Family.ADWAITA),
    (Compositor.KDE, Family.BREEZE),
    (Compositor.COSMIC, Family.COSMIC),
    (Compositor.SWAY, Family.ADWAITA),
    (Compositor.HYPRLAND, Family.ADWAITA),
])
def test_each_desktop_lends_its_family(compositor, family):
    assert backend_for(compositor).look_family is family


def test_the_portal_accent_becomes_a_colour_name():
    assert accent_from((0.2078431397676468, 0.5176470875740051, 0.8941176533699036)) == "#3584e4"


@pytest.mark.parametrize("unset", [(-1.0, -1.0, -1.0), (2.0, 0.0, 0.0), None, "blue", (0.1, 0.2)])
def test_an_unset_or_unreadable_portal_accent_is_none(unset):
    assert accent_from(unset) is None


class _Message:
    def __init__(self, *arguments):
        self._arguments = list(arguments)

    def arguments(self):
        return self._arguments


def _watched_appearance():
    appearance, changes = PortalAppearance(bus=MagicMock()), []
    appearance.on_change(lambda: changes.append(appearance.accent()))
    return appearance, changes


def test_a_new_desktop_accent_is_announced():
    appearance, changes = _watched_appearance()
    appearance._setting_changed(_Message("org.freedesktop.appearance", "accent-color", (0.0, 0.0, 1.0)))
    assert changes == ["#0000ff"]


def test_other_settings_and_the_same_accent_again_are_not_announced():
    appearance, changes = _watched_appearance()
    appearance._setting_changed(_Message("org.freedesktop.appearance", "color-scheme", 1))
    appearance._setting_changed(_Message("org.freedesktop.appearance", "accent-color", (0.0, 0.0, 1.0)))
    appearance._setting_changed(_Message("org.freedesktop.appearance", "accent-color", (0.0, 0.0, 1.0)))
    assert changes == ["#0000ff"]
