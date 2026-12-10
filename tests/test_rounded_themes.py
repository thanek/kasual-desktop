"""Tests for wearing a theme with its corners rounded to the chosen level."""

import pytest

from kasual_kit.corners import concentric
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.theme import SIMPLE_THEME, Shapes, with_roundness


def _shapes(card_radius=40, **corners):
    return Shapes(card_radius=card_radius, pill_radius=40, tile_radius=32, tooltip_radius=6, **corners)


def test_at_full_roundness_a_theme_keeps_its_own_corners():
    assert with_roundness(SIMPLE_THEME, 1.0).shapes == SIMPLE_THEME.shapes


def test_without_roundness_every_corner_is_square():
    shapes = with_roundness(SIMPLE_THEME, 0.0).shapes
    assert {shapes.card_radius, shapes.pill_radius, shapes.tile_radius, shapes.tooltip_radius,
            shapes.row_radius, shapes.control(60)} == {0}


def test_the_corners_in_between_are_interpolated():
    shapes = Shapes(card_radius=30, pill_radius=40, tile_radius=32, tooltip_radius=6).scaled(1 / 3)
    assert (shapes.card_radius, shapes.pill_radius, shapes.tile_radius, shapes.tooltip_radius,
            shapes.control(60)) == (10, 13, 11, 2, 10)


def test_a_control_is_a_capsule_unless_the_theme_rounds_it_less():
    assert _shapes().control(60) == 30
    assert _shapes(control_radius=12).control(60) == 12


@pytest.mark.parametrize("height", [20, 59, 60])
def test_a_control_is_never_rounder_than_qt_can_draw(height):
    assert _shapes(control_radius=40).control(height) == height // 2
    assert _shapes().control(height) == height // 2


def test_a_list_row_follows_the_corner_of_its_card():
    assert _shapes(card_radius=40).row_radius == 16


def test_a_list_row_in_a_barely_rounded_card_stays_rounded():
    assert _shapes(card_radius=16).row_radius == 12


def test_a_list_row_is_no_rounder_than_the_controls_of_a_barely_rounded_theme():
    assert _shapes(card_radius=16, control_radius=10).row_radius == 10


def test_a_corner_inside_another_gives_up_the_distance_between_them():
    assert concentric(40, 8) == 32
    assert concentric(8, 40) == 0


def test_a_theme_keeps_its_colours_whatever_its_corners():
    assert with_roundness(SIMPLE_THEME, 0.0).colors == SIMPLE_THEME.colors


@pytest.mark.parametrize("roundness, radius", [(0.0, 0), (2 / 3, 19), (1.0, 28)])
def test_the_chromes_own_corners_follow_the_theme(roundness, radius):
    styles.use(with_roundness(SIMPLE_THEME, roundness))
    try:
        assert styles.rounded(28) == radius
    finally:
        styles.use(SIMPLE_THEME)
