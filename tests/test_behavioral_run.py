"""Choosing behavioral scenarios by name or by pattern."""

import pytest

from tests.behavioral.harness.session import Scenario
from tests.behavioral.run import names_matching, shuffled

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


def test_a_shuffled_run_prints_the_order_it_takes(capsys):
    scenarios = [Scenario(name=name, title='', body=lambda _session: None) for name in NAMES]

    order = [scenario.name for scenario in shuffled(scenarios)]

    assert sorted(order) == sorted(NAMES)
    assert capsys.readouterr().out.strip().endswith('run.py ' + ' '.join(order))
