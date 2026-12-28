"""Takes back what this copy of Kasual Desktop wrote to the registry, before the uninstaller deletes it."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(_ROOT / "lib"), str(_ROOT / "apps" / "web")]


def main() -> None:
    from infrastructure.windows.autostart import WindowsAutostart, command_running
    from web import unregister_own_bridge

    WindowsAutostart(command_running(Path(__file__).with_name("windows_main.py").resolve())).withdraw()
    unregister_own_bridge()


if __name__ == "__main__":
    main()
