"""A stand-in for a game with a launcher, shared by the app and the harness reading it: one tile per way of behaving, each with an app id of its own."""

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

SPLASH_TITLE = 'Fake Splash'
LAUNCHER_TITLE = 'Fake Launcher'
GAME_TITLE = 'Fake Game'

STARTING = 'starting'
SPLASH = 'splash'
LAUNCHER = 'launcher'
LOADING = 'loading'
WINDOWED_GAME = 'windowed_game'
GAME = 'game'

STRAIGHT_TO_FULLSCREEN = 'straight-to-fullscreen'
WINDOWED_FIRST = 'windowed-first'
SLOW_START = 'slow-start'
LAUNCHER_STAYS = 'launcher-stays'
SPLASH_FIRST = 'splash-first'

APP_SCRIPT = Path(__file__).resolve().parent / 'app.py'
TILE_ROLE = 'tile'
LAUNCH_ROLE = 'launch'


@dataclass(frozen=True)
class FakeTile:
    mode: str
    name: str

    @property
    def tile_id(self) -> str:
        return f'fake-game-{self.mode}'

    @property
    def app_id(self) -> str:
        return f'kasual-fake-game-{self.mode}'

    def state_file(self) -> Path:
        return _runtime_dir() / f'{self.app_id}.json'


TILES = (
    FakeTile(STRAIGHT_TO_FULLSCREEN, 'Fake Game'),
    FakeTile(WINDOWED_FIRST, 'Fake Windowed'),
    FakeTile(SLOW_START, 'Fake Slow'),
    FakeTile(LAUNCHER_STAYS, 'Fake Stays'),
    FakeTile(SPLASH_FIRST, 'Fake Splash Screen'),
)


def tile_for(mode: str) -> FakeTile:
    return next(tile for tile in TILES if tile.mode == mode)


def _runtime_dir() -> Path:
    return Path(os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir())
