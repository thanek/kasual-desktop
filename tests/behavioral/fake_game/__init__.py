"""A stand-in for a game with a launcher, shared by the app and the harness reading it."""

import os
import tempfile
from pathlib import Path

APP_ID = 'kasual-fake-game'
TILE_ID = 'fake-game'
LAUNCHER_TITLE = 'Fake Launcher'
GAME_TITLE = 'Fake Game'

LAUNCHER = 'launcher'
GAME = 'game'

APP_SCRIPT = Path(__file__).resolve().parent / 'app.py'
TILE_ROLE = 'tile'
LAUNCH_ROLE = 'launch'


def state_file() -> Path:
    runtime_dir = os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir()
    return Path(runtime_dir) / f'{APP_ID}.json'
