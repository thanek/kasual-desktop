"""Tests for the corners an app takes over from Kasual Desktop."""

import pytest

from kasual_kit.corners import CORNERS_ENV, Corners, kasual_desktop_corners


@pytest.mark.parametrize("corners", [
    Corners(card_radius=27, roundness=2 / 3),
    Corners(card_radius=16, control_radius=10),
    Corners(card_radius=0, roundness=0.0),
])
def test_an_app_reads_back_what_kasual_desktop_told_it(monkeypatch, corners):
    monkeypatch.setenv(CORNERS_ENV, corners.for_apps())
    assert kasual_desktop_corners() == corners


def test_an_app_started_on_its_own_wears_the_default_corners(monkeypatch):
    monkeypatch.delenv(CORNERS_ENV, raising=False)
    assert kasual_desktop_corners() == Corners(card_radius=40)


@pytest.mark.parametrize("told", ["", "round", "[]", "{}", '{"card_radius": null}'])
def test_corners_an_app_cannot_read_are_the_default_ones(monkeypatch, told):
    monkeypatch.setenv(CORNERS_ENV, told)
    assert kasual_desktop_corners() == Corners(card_radius=40)


def test_a_low_card_is_no_rounder_than_qt_can_draw():
    assert Corners(card_radius=40).card(60) == 30


def test_a_menu_is_no_rounder_than_its_capsule_rows_allow():
    assert Corners(card_radius=44).menu(row_height=70, inset=8) == 43
    assert Corners(card_radius=16).menu(row_height=70, inset=8) == 16
