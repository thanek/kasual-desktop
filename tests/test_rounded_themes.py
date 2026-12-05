"""Tests for wearing a theme with its corners rounded to the chosen level."""

import pytest

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.theme import SIMPLE_THEME, Shapes, with_roundness


def test_at_full_roundness_a_theme_keeps_its_own_corners():
    assert with_roundness(SIMPLE_THEME, 1.0).shapes == SIMPLE_THEME.shapes


def test_without_roundness_every_corner_is_square():
    shapes = with_roundness(SIMPLE_THEME, 0.0).shapes
    assert {shapes.card_radius, shapes.pill_radius, shapes.tile_radius, shapes.dialog_radius,
            shapes.menu_radius, shapes.row_radius, shapes.tooltip_radius} == {0}


def test_the_corners_in_between_are_interpolated():
    shapes = Shapes(card_radius=30, pill_radius=40, tile_radius=32, dialog_radius=25,
                    menu_radius=24, row_radius=8, tooltip_radius=6).scaled(1 / 3)
    assert (shapes.card_radius, shapes.pill_radius, shapes.tile_radius, shapes.dialog_radius,
            shapes.menu_radius, shapes.row_radius, shapes.tooltip_radius) == (10, 13, 11, 8, 8, 3, 2)


def test_a_theme_keeps_its_colours_whatever_its_corners():
    assert with_roundness(SIMPLE_THEME, 0.0).colors == SIMPLE_THEME.colors


@pytest.mark.parametrize("roundness, radius", [(0.0, 0), (2 / 3, 19), (1.0, 28)])
def test_the_chromes_own_corners_follow_the_theme(roundness, radius):
    styles.use(with_roundness(SIMPLE_THEME, roundness))
    try:
        assert styles.rounded(28) == radius
    finally:
        styles.use(SIMPLE_THEME)
