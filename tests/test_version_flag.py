"""kasual-desktop --version answers without starting the desktop."""

import os
import subprocess
import sys
from pathlib import Path

from version import get_version

_ROOT = Path(__file__).resolve().parent.parent
_DEV_LAUNCHER = (
    ("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "kasual.ps1")
    if sys.platform == "win32" else ("bash", "kasual.sh")
)


def _run(*command: str) -> subprocess.CompletedProcess:
    environment = {key: value for key, value in os.environ.items()
                   if key not in ("WAYLAND_DISPLAY", "DISPLAY")}
    return subprocess.run(command, cwd=_ROOT, env=environment, capture_output=True,
                          text=True, timeout=30)


def test_main_prints_the_version_and_exits():
    result = _run(sys.executable, "src/main.py", "--version")

    assert result.returncode == 0
    assert result.stdout == f"Kasual Desktop {get_version()}\n"


def test_dev_launcher_forwards_the_flag():
    result = _run(*_DEV_LAUNCHER, "--version")

    assert result.returncode == 0
    assert result.stdout == f"Kasual Desktop {get_version()}\n"
