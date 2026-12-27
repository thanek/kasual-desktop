"""Where Firefox is installed on Windows, and the signed Kasual Desktop Pad it is given."""

from __future__ import annotations

import shutil
import winreg
from pathlib import Path

_APP_PATH = r"Software\Microsoft\Windows\CurrentVersion\App Paths\firefox.exe"
PAD_EXTENSION = (Path(__file__).resolve().parents[2]
                 / "packaging" / "firefox-extension" / "signed" / "kasual-pad@consoledesktop.org.xpi")


def installed_firefox() -> str | None:
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            path = winreg.QueryValue(hive, _APP_PATH).strip('"')
        except OSError:
            continue
        if Path(path).is_file():
            return path
    return shutil.which("firefox")


def firefox_takes_the_pad() -> bool:
    return PAD_EXTENSION.is_file() and installed_firefox() is not None
