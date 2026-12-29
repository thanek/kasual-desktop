#!/usr/bin/env python3
"""Run the behavioral scenarios against a live Kasual Desktop session.

    python3 tests/behavioral/run.py            run them all but the ignored ones
    python3 tests/behavioral/run.py steam_game steam_game_cold
                                               run these, in this order, ignored or not
    python3 tests/behavioral/run.py 'fake_game_*'
                                               run every one the pattern matches
    python3 tests/behavioral/run.py --game w3  the game scenarios play The Witcher 3,
                                               not Sheepy
    python3 tests/behavioral/run.py --shuffle  in a random order, printed so it can be repeated
    python3 tests/behavioral/run.py --list     what there is, and what each one needs

Kasual Desktop has to be up first, with the test API on, on a seeded throwaway
catalog so the tiles the scenarios need are there regardless of the machine's own
config:

    ./tests_behav.sh prepare               the repo's Kasual Desktop
    ./tests_behav.sh prepare --installed   the installed package

It waits there off screen — with no controller connected it shows nothing — until
the run creates its virtual pad, which is what brings it up.
"""

from __future__ import annotations

import argparse
import fnmatch
import importlib
import pkgutil
import random
import sys
from collections.abc import Callable
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for path in (REPO_ROOT, REPO_ROOT / 'src', REPO_ROOT / 'lib'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from tests.behavioral.harness import progress, requirements, steam_games  # noqa: E402
from tests.behavioral.harness.session import Scenario  # noqa: E402


RUN_ON_WINDOWS = frozenset({
    'fake_game_fullscreen', 'fake_game_launcher_stays', 'fake_game_slow_start',
    'fake_game_splash', 'fake_game_windowed', 'file_browser', 'keyboard_navigation',
    'menu_commands', 'minimize', 'notification_popups', 'only_kd_on_screen', 'pad_layouts',
    'parked_mouse', 'pointer_hiding', 'running_tile', 'steam_bpm', 'steam_game', 'steam_game_cold',
    'steam_game_via_bpm', 'tile_color', 'web_kiosk',
})


def _not_on_windows_yet(name: str) -> Scenario:
    return Scenario(name=name, title='not covered on Windows yet', body=lambda _session: None,
                    unsupported_when=lambda: 'the harness does not cover it on Windows yet')


def _discover() -> dict[str, Scenario]:
    import tests.behavioral.scenarios as package

    found: dict[str, Scenario] = {}
    for module in pkgutil.iter_modules(package.__path__):
        if sys.platform == 'win32' and module.name not in RUN_ON_WINDOWS:
            found[module.name] = _not_on_windows_yet(module.name)
            continue
        loaded = importlib.import_module(f'{package.__name__}.{module.name}')
        scenario = getattr(loaded, 'SCENARIO', None)
        if scenario is not None:
            found[scenario.name] = scenario
    return dict(sorted(found.items()))


def names_matching(patterns: list[str], names: list[str]) -> list[str]:
    matched: dict[str, None] = {}
    for pattern in patterns:
        found = fnmatch.filter(names, pattern)
        if not found:
            raise ValueError(f'no scenario matches {pattern!r} (choose from {", ".join(names)})')
        matched.update(dict.fromkeys(found))
    return list(matched)


def shuffled(scenarios: list[Scenario]) -> list[Scenario]:
    order = random.sample(scenarios, len(scenarios))
    print(f'shuffled, to repeat this order: run.py {" ".join(s.name for s in order)}', flush=True)
    return order


def _print_list(scenarios: dict[str, Scenario]) -> None:
    for scenario in scenarios.values():
        print(f'\n{scenario.name} — {scenario.title}')
        if scenario.ignored_because:
            print(f'  IGNORED: {scenario.ignored_because}')
        if scenario.not_implemented_on:
            print(f'  SKIPPED on: {", ".join(sorted(scenario.not_implemented_on))}')
        if scenario.unsupported_when is not None:
            print('  SKIPPED where this machine is unsupported')
        for requirement in requirements.applying_here(requirements.BASE + scenario.requires):
            mark = ' ' if requirement.verify else '!'
            print(f'  [{mark}] {requirement.description}')
    print('\n  [!] cannot be verified by the harness — confirm it yourself.')


def _run(chosen: list[Scenario], left_out: list[tuple[str, Scenario, str]]) -> int:
    if len(chosen) == 1 and not left_out:
        return chosen[0].run()
    outcomes = {scenario.name: scenario.run() for scenario in chosen}
    print('\n' + '─' * 72)
    for name, code in outcomes.items():
        print(f'{"OK     " if code == 0 else "FAILED "}  {name}')
    for verdict, scenario, reason in left_out:
        print(f'{verdict:7}  {scenario.name} — {reason}')
    return 0 if all(code == 0 for code in outcomes.values()) else 1


def _left_out(scenario: Scenario) -> tuple[str, Scenario, str] | None:
    if scenario.ignored_because:
        return 'IGNORED', scenario, scenario.ignored_because
    return _skipped(scenario)


def _skipped(scenario: Scenario) -> tuple[str, Scenario, str] | None:
    skipped = scenario.skipped_because()
    if skipped:
        return 'SKIPPED', scenario, skipped
    return None


def _add_game_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument('--game', choices=sorted(steam_games.GAMES),
                        default=steam_games.SHEEPY.key,
                        help='the Steam game the game scenarios play (default: '
                             f'{steam_games.SHEEPY.key})')


def _choose_the_game_before_the_scenarios_load() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    _add_game_option(parser)
    steam_games.choose(parser.parse_known_args()[0].game)


def main() -> int:
    _choose_the_game_before_the_scenarios_load()
    scenarios = _discover()
    parser = argparse.ArgumentParser(
        description='Behavioral scenarios for Kasual Desktop, against the live Wayland '
                    'session (KDE, GNOME, Hyprland or Sway). With no arguments, runs '
                    'all but the ignored ones.')
    parser.add_argument('scenario', nargs='*',
                        help='run only these, in the order given; a pattern such as '
                             "'fake_game_*' stands for every scenario it matches")
    parser.add_argument('--list', action='store_true',
                        help='list the scenarios and what each one needs, and run nothing')
    parser.add_argument('--notify', action='store_true',
                        help='raise a desktop notification when a long wait begins, so a '
                             'watcher away from the terminal can decide to wait or abort')
    parser.add_argument('--shuffle', action='store_true',
                        help='run them in a random order, printed first as the names to '
                             'pass back to repeat it')
    _add_game_option(parser)
    args = parser.parse_args()
    arrange = shuffled if args.shuffle else list

    progress.configure(notify=args.notify)

    if args.list:
        _print_list(scenarios)
        return 0
    if args.scenario:
        try:
            names = names_matching(args.scenario, list(scenarios))
        except ValueError as unknown:
            parser.error(str(unknown))
        return _run_without_left_out([scenarios[name] for name in names], _skipped, arrange)
    return _run_without_left_out(list(scenarios.values()), _left_out, arrange)


def _run_without_left_out(
    candidates: list[Scenario],
    leaves_out: Callable[[Scenario], tuple[str, Scenario, str] | None],
    arrange: Callable[[list[Scenario]], list[Scenario]],
) -> int:
    left_out = {scenario.name: leaves_out(scenario) for scenario in candidates}
    return _run(arrange([s for s in candidates if left_out[s.name] is None]),
                [entry for entry in left_out.values() if entry is not None])


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)   # the session's teardown still tore the game and Steam down
