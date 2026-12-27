"""Choosing behavioral scenarios by name or by pattern."""

import pytest

from tests.behavioral.run import MISSING_ON_WINDOWS, RUN_ON_WINDOWS, names_matching

NAMES = ['fake_game_fullscreen', 'fake_game_splash', 'minimize', 'steam_bpm']


def test_names_keep_the_order_given():
    assert names_matching(['steam_bpm', 'minimize'], NAMES) == ['steam_bpm', 'minimize']


def test_a_pattern_stands_for_every_name_it_matches():
    assert names_matching(['fake_game_*'], NAMES) == ['fake_game_fullscreen', 'fake_game_splash']


def test_a_name_matched_twice_runs_once():
    assert names_matching(['fake_game_splash', 'fake_game_*'], NAMES) == [
        'fake_game_splash', 'fake_game_fullscreen']


def test_a_pattern_matching_nothing_is_refused():
    with pytest.raises(ValueError, match='fake_games'):
        names_matching(['fake_games'], NAMES)


def test_a_scenario_missing_on_windows_is_not_also_listed_as_running_there():
    assert not RUN_ON_WINDOWS & MISSING_ON_WINDOWS.keys()
