"""The freedesktop base directories; a variable set but empty counts as unset."""

import os
from pathlib import Path

_FLATPAK_EXPORTS = (
    Path("/var/lib/flatpak/exports/share"),
    Path("~/.local/share/flatpak/exports/share"),
)


def config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def config_dirs() -> list[Path]:
    return [config_home(), *_listed("XDG_CONFIG_DIRS", "/etc/xdg")]


def data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def system_data_dirs() -> list[Path]:
    return _listed("XDG_DATA_DIRS", "/usr/local/share:/usr/share")


def data_dirs() -> list[Path]:
    return [data_home(), *system_data_dirs()]


def application_dirs() -> list[str]:
    exports = [directory.expanduser() for directory in _FLATPAK_EXPORTS]
    return [str(directory / "applications") for directory in (*data_dirs(), *exports)]


def _listed(variable: str, default: str) -> list[Path]:
    return [Path(directory)
            for directory in (os.environ.get(variable) or default).split(":") if directory]
