#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
for path in (REPO, REPO / 'src', REPO / 'lib'):
    sys.path.insert(0, str(path))

PALETTE_PICTURE = '_palette_picture'
DEFAULTS = {"background_hint_shown": True, "wallpaper": "system", "hidden_libraries": ["Recommended apps"]}


def provision_starter_tiles() -> None:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PyQt6.QtGui import QGuiApplication, QIcon

    from domain.provisioning.catalog import starter_candidates
    from infrastructure.common.catalog.app_config import DesktopAppProvisioning
    from infrastructure.linux.catalog.app_discovery import WhichAppDiscovery

    class EveryStarterApp(WhichAppDiscovery):
        def is_available(self, command: str) -> bool:
            return True

    app = QGuiApplication([])
    QIcon.setThemeName(os.environ.get('ICON_THEME', 'Adwaita'))
    DesktopAppProvisioning().provision(starter_candidates(EveryStarterApp(), str(REPO)))
    del app


def add_game_tile(apps: Path, game: Path) -> None:
    icon = game / 'data' / 'supertuxkart_256.png'
    (apps / 'supertuxkart.desktop').write_text(
        f"[Desktop Entry]\nType=Application\nName=SuperTuxKart\nExec={HERE / 'supertuxkart.sh'}\n"
        f"Icon={icon}\nCategories=Game;\nX-Kasual-Order=1\n")


def with_palette_from_picture(prefs: dict) -> dict:
    picture = prefs.pop(PALETTE_PICTURE, None)
    if not picture:
        return prefs
    from domain.appearance.palette import palette_of, to_hex
    from infrastructure.common.qt.ui.picture_pixels import picture_pixels

    animation = prefs['wallpaper_animation']
    palette = palette_of(picture_pixels(picture))
    return {
        **prefs,
        'wallpaper_palettes': {animation: [to_hex(color) for color in palette.colors]},
        'wallpaper_palette_folders': {animation: str(Path(picture).parent)},
    }


def write_preferences(target: Path, prefs: dict) -> None:
    pref_file = target / 'preferences.json'
    current = json.loads(pref_file.read_text()) if pref_file.exists() else {}
    pref_file.write_text(json.dumps({**current, **DEFAULTS, **with_palette_from_picture(prefs)}, indent=2))


def main() -> None:
    target = Path(sys.argv[1])
    prefs = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    target.mkdir(parents=True, exist_ok=True)
    os.environ['KD_CONFIG_DIR'] = str(target)
    provision_starter_tiles()
    if 'SUPERTUXKART' in os.environ:
        add_game_tile(target / 'apps', Path(os.environ['SUPERTUXKART']))
    write_preferences(target, prefs)


if __name__ == '__main__':
    main()
