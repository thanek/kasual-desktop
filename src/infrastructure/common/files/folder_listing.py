"""What a folder offers a file picker: its subfolders first, then the files the picker accepts, hidden ones left out."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FolderEntry:
    path: Path
    is_folder: bool


def folder_entries(folder: Path, accepts: Callable[[Path], bool]) -> list[FolderEntry]:
    try:
        visible = [child for child in folder.iterdir() if not child.name.startswith(".")]
    except OSError:
        return []
    folders = [FolderEntry(child, True) for child in _by_name(visible) if child.is_dir()]
    files = [FolderEntry(child, False) for child in _by_name(visible)
             if child.is_file() and accepts(child)]
    return folders + files


def _by_name(paths: list[Path]) -> list[Path]:
    return sorted(paths, key=lambda path: path.name.casefold())
