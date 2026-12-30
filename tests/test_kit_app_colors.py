"""Tests for the colours an app takes over from Kasual Desktop."""

from dataclasses import fields

import pytest

from infrastructure.common.qt.ui.theme import GLASS_THEME, SIMPLE_THEME
from kasual_kit.app_colors import COLORS_ENV, AppColors, kasual_desktop_colors


def _shared(colors):
    return {field.name: getattr(colors, field.name) for field in fields(AppColors)}


def test_an_app_reads_back_the_colors_of_the_worn_theme(monkeypatch):
    monkeypatch.setenv(COLORS_ENV, GLASS_THEME.colors.for_apps())
    assert _shared(kasual_desktop_colors()) == _shared(GLASS_THEME.colors)


def test_an_app_started_on_its_own_wears_the_simple_theme(monkeypatch):
    monkeypatch.delenv(COLORS_ENV, raising=False)
    assert _shared(kasual_desktop_colors()) == _shared(SIMPLE_THEME.colors)


@pytest.mark.parametrize("told", ["", "blue", "[]", "{}", '{"accent": "#ffffff"}'])
def test_colors_an_app_cannot_read_are_the_default_ones(monkeypatch, told):
    monkeypatch.setenv(COLORS_ENV, told)
    assert _shared(kasual_desktop_colors()) == _shared(SIMPLE_THEME.colors)
