"""Sway's config as Sway reads it, with the included files in their place."""

import glob
import os
import re
from collections.abc import Callable, Iterator
from pathlib import Path

_INCLUDE = re.compile(r"^\s*include\s+(.+?)\s*$")


def user_config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "sway"


def read_config(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def config_lines(config: str, directory: Path, read: Callable[[str], str] = read_config,
                 seen: frozenset[str] = frozenset()) -> Iterator[str]:
    for line in config.splitlines():
        include = _INCLUDE.match(line)
        if include is None:
            yield line
            continue
        for path in _included_paths(include[1], directory):
            if path not in seen:
                yield from config_lines(read(path), Path(path).parent, read, seen | {path})


def _included_paths(pattern: str, directory: Path) -> list[str]:
    expanded = os.path.expanduser(pattern.strip("'\""))
    return sorted(glob.glob(os.path.join(directory, expanded)))
