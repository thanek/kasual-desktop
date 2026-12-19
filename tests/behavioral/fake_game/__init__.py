"""A stand-in for a game with a launcher, shared by the app and the harness reading it; the harness picks how it behaves through the mode file."""

import os
import tempfile
from pathlib import Path

APP_ID = 'kasual-fake-game'
TILE_ID = 'fake-game'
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
MODES = (STRAIGHT_TO_FULLSCREEN, WINDOWED_FIRST, SLOW_START, LAUNCHER_STAYS, SPLASH_FIRST)

APP_SCRIPT = Path(__file__).resolve().parent / 'app.py'
TILE_ROLE = 'tile'
LAUNCH_ROLE = 'launch'


def _runtime_dir() -> Path:
    return Path(os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir())


def state_file() -> Path:
    return _runtime_dir() / f'{APP_ID}.json'


def mode_file() -> Path:
    return _runtime_dir() / f'{APP_ID}.mode'


def chosen_mode() -> str:
    try:
        mode = mode_file().read_text().strip()
    except OSError:
        return STRAIGHT_TO_FULLSCREEN
    return mode if mode in MODES else STRAIGHT_TO_FULLSCREEN
