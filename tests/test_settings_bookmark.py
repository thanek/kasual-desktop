"""Tests for carrying the place in the settings across a restart in place."""

from domain.appearance.settings import SettingsPlace
from infrastructure.common.lifecycle.settings_bookmark import EnvironmentSettingsBookmark


def test_the_kept_place_comes_back_once():
    environment = {}
    EnvironmentSettingsBookmark(environment).keep(SettingsPlace(3, 7))
    after_restart = EnvironmentSettingsBookmark(environment)
    assert (after_restart.take(), after_restart.take()) == (SettingsPlace(3, 7), None)


def test_no_place_without_a_restart_back_to_the_settings():
    assert EnvironmentSettingsBookmark({}).take() is None


def test_a_garbled_place_is_dropped():
    environment = {"KD_RETURN_TO_SETTINGS": "three:seven"}
    assert (EnvironmentSettingsBookmark(environment).take(), environment) == (None, {})
