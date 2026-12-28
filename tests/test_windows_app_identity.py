import re
from pathlib import Path

from infrastructure.windows.app_identity import APP_USER_MODEL_ID

_INSTALLER = Path(__file__).resolve().parent.parent / "packaging" / "windows" / "kasual-desktop.iss"


def test_every_installed_shortcut_carries_the_id_of_the_running_app():
    script = _INSTALLER.read_text(encoding="utf-8")
    shortcuts = re.search(r"^\[Icons\]\n(.*?)^\[", script, re.S | re.M).group(1).strip().splitlines()

    assert shortcuts
    assert all(f'AppUserModelID: "{APP_USER_MODEL_ID}"' in shortcut for shortcut in shortcuts)
