#!/usr/bin/env python3
"""Materialise a throwaway config directory and print its KD_CONFIG_DIR export.

    eval "$(python3 tests/behavioral/prepare_config.py --seed)"
    KD_TEST_API=1 ./kasual.sh

    --seed    a provisioned catalog holding just the tiles the scenarios touch
    --empty   an unprovisioned directory (no marker) — for the onboarding flow
    --dir P   use P instead of a fresh temp directory
    --display D   put Kasual Desktop on the screen named D (DP-1, HDMI-1, ...)
    --installed   the tiles launch the installed package's apps, not the repo's
    --theme T     Kasual Desktop wears theme T (simple, glass, system), not the default

Only the ``export`` line goes to stdout, so the eval above is safe; everything
else is on stderr. On Windows it is the bare directory, for tests_behav.ps1 to export.

The config also comes with Kasual Desktop's HUD setup card and its background hint
marked as seen. No card may interrupt a run, and no notification may sit among the
popups a scenario counts. The fix the card offers is one the run must not take: MangoHud in
the session's environment loads it into every app the scenarios launch, the bundled
File Browser included, where it aborts them. Each scenario arms its own game instead.
"""

from __future__ import annotations

import argparse
import os
import shlex
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for path in (REPO_ROOT, REPO_ROOT / 'src', REPO_ROOT / 'lib'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from domain.appearance.theme import THEMES  # noqa: E402
from domain.appearance.wallpaper import WallpaperSource  # noqa: E402
from domain.catalog.app import App  # noqa: E402
from domain.input.vocabulary import Trigger  # noqa: E402
from domain.provisioning.candidate import CandidateApp  # noqa: E402
from domain.provisioning.catalog import starter_candidates  # noqa: E402
from domain.provisioning.ports import AppDiscovery  # noqa: E402
from infrastructure.common.catalog.steam_library import SteamLibrary  # noqa: E402
from tests.behavioral import fake_game  # noqa: E402
from tests.behavioral.harness import kiosk_page, steam_games  # noqa: E402
from tests.behavioral.harness.game import HUD_ENV, STEAM_DIR, claim_shared_steam  # noqa: E402
from tests.behavioral.harness.product import INSTALLED, REPO, Product  # noqa: E402
from tests.behavioral.harness.steam_games import TestGame  # noqa: E402


class _SeedDiscovery(AppDiscovery):
    """Reports Steam present and every icon absent, so the seed never varies with
    the machine it runs on."""

    def is_available(self, command: str) -> bool:
        return command == 'steam'

    def runs_the_web_kiosk(self) -> bool:
        return False

    def system_icon(self, names: tuple[str, ...]) -> str | None:
        return None

    def extra_candidates(self) -> list[CandidateApp]:
        return []


def _game_tile(game: TestGame, order: int) -> CandidateApp:
    return CandidateApp(
        key=game.tile_id,
        app=App(
            name=game.name,
            command='steam',
            args=(game.steam_url,),
            icon_theme='steam',
            color=game.tile_color,
            recall_menu_trigger=Trigger.HOME_HOLD,
            env=dict(HUD_ENV),
            categories=('Game',),
        ),
        order=order,
        default_selected=True,
    )


def _fake_game(tile: fake_game.FakeTile, order: int, interpreter: str = sys.executable,
               env: Mapping[str, str] | None = None) -> CandidateApp:
    return CandidateApp(
        key=tile.tile_id,
        app=App(
            name=tile.name,
            command=interpreter,
            args=(str(fake_game.APP_SCRIPT), fake_game.TILE_ROLE, tile.mode),
            wm_class=tile.app_id,
            env=dict(env or {}),
            icon='fa5s.gamepad',
            color='#7c2d12',
            recall_menu_trigger=Trigger.HOME_HOLD,
            categories=('Game',),
        ),
        order=order,
        default_selected=True,
    )


def _fake_games_named_by_their_exe(config_dir: Path) -> list[CandidateApp]:
    from tests.behavioral.harness.named_interpreter import NamedInterpreters
    interpreters = NamedInterpreters(config_dir / 'fake-game')
    return [_fake_game(tile, order, interpreters.named(tile.app_id), interpreters.environment)
            for order, tile in enumerate(fake_game.TILES, start=30)]


def _kiosk_launch(product: Product) -> tuple[str, tuple[str, ...], dict[str, str]]:
    if sys.platform == 'win32':
        from tests.behavioral.harness import marionette
        return sys.executable, (str(product.root / 'apps' / 'web' / 'web.py'),), marionette.ENABLED
    return f'{product.root}/apps/web/web.sh', (), {}


def _the_kiosk_page(config_dir: Path, product: Product) -> CandidateApp:
    command, args, env = _kiosk_launch(product)
    return CandidateApp(
        key=kiosk_page.TILE_ID,
        app=App(
            name='Kiosk test page',
            command=command,
            args=(*args, kiosk_page.URL),
            wm_class=kiosk_page.APP_ID,
            icon='fa5s.globe',
            color='#4c566a',
            env={'XDG_DATA_HOME': str(config_dir / 'web-data'), **env},
        ),
        order=50,
        default_selected=True,
    )


def _steam_library() -> SteamLibrary:
    if sys.platform == 'win32':
        return SteamLibrary([STEAM_DIR])
    from infrastructure.linux.catalog.game_libraries import steam_library
    return steam_library()


def _installed(game: TestGame) -> bool:
    return any(tile.key == f'steam_{game.appid}' for tile in _steam_library().shelf().games)


def _game_tiles() -> list[CandidateApp]:
    return [_game_tile(game, order)
            for order, game in enumerate(steam_games.GAMES.values(), start=20)
            if game is steam_games.SHEEPY or _installed(game)]


def _seed_candidates(config_dir: Path, product: Product) -> list[CandidateApp]:
    if sys.platform == 'win32':
        from infrastructure.windows.catalog.app_discovery import builtin_candidates
        steam = [tile for tile in starter_candidates(_SeedDiscovery(), str(product.root))
                 if tile.key == 'steam']
        return (builtin_candidates() + steam + _game_tiles()
                + _fake_games_named_by_their_exe(config_dir)
                + [_the_kiosk_page(config_dir, product)])
    candidates = starter_candidates(_SeedDiscovery(), str(product.root))
    candidates.extend(_game_tiles())
    candidates.extend(_fake_game(tile, order)
                      for order, tile in enumerate(fake_game.TILES, start=30))
    candidates.append(_the_kiosk_page(config_dir, product))
    return candidates


def _connected_displays() -> list[str]:
    if sys.platform != 'win32':
        os.environ.setdefault('QT_QPA_PLATFORM', 'wayland')
    from PyQt6.QtGui import QGuiApplication

    from infrastructure.common.qt.ui.screen_placement import QtDisplays
    app = QGuiApplication([])
    names = [display.id for display in QtDisplays().connected()]
    del app
    return names


def _connected_display(name: str) -> str:
    connected = _connected_displays()
    if name not in connected:
        raise argparse.ArgumentTypeError(
            f'no screen named {name!r}; connected: {", ".join(connected)}')
    return name


def _keep_the_screen_still_for_comparisons() -> None:
    from infrastructure.common.catalog.preferences import DesktopWallpaperPreference
    DesktopWallpaperPreference().set_source(WallpaperSource.SYSTEM)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--seed', action='store_const', const='seed', dest='mode')
    mode.add_argument('--empty', action='store_const', const='empty', dest='mode')
    parser.add_argument('--dir')
    parser.add_argument('--display', type=_connected_display)
    parser.add_argument('--theme', choices=THEMES)
    parser.add_argument('--installed', action='store_const', const=INSTALLED,
                        default=REPO, dest='product')
    parser.set_defaults(mode='seed')
    args = parser.parse_args()
    if not args.product.root.is_dir():
        parser.error(f'Kasual Desktop is not installed in {args.product.root}')

    target = Path(args.dir) if args.dir else Path(tempfile.mkdtemp(prefix='kasual-config-'))
    target.mkdir(parents=True, exist_ok=True)

    os.environ['KD_CONFIG_DIR'] = str(target)
    claim_shared_steam()

    if args.mode == 'seed':
        from infrastructure.common.catalog.app_config import DesktopAppProvisioning
        DesktopAppProvisioning().provision(_seed_candidates(target, args.product))
        print(f'seeded {target} with the scenario tiles', file=sys.stderr)
    else:
        print(f'empty {target} — first launch will run onboarding', file=sys.stderr)

    from infrastructure.common.catalog.preferences import (
        DesktopBackgroundHintMemory, DesktopDisplayPreference, DesktopThemePreference,
    )
    DesktopBackgroundHintMemory().mark_shown()
    _keep_the_screen_still_for_comparisons()
    if args.display is not None:
        DesktopDisplayPreference().set_preferred(args.display)
    if args.theme is not None:
        DesktopThemePreference().set_chosen(args.theme)

    print(target if sys.platform == 'win32' else f'export KD_CONFIG_DIR={shlex.quote(str(target))}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
