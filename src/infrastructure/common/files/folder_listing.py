"""What a folder offers a file picker: its subfolders first, then the files the picker accepts, hidden ones left out. Above the drives of Windows lies a place that lists them."""

import os
import stat
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FolderEntry:
    path: Path
    is_folder: bool


ALL_DRIVES = Path("all drives")


def folder_above(folder: Path) -> Path | None:
    if folder == ALL_DRIVES:
        return None
    if folder.parent != folder:
        return folder.parent
    return ALL_DRIVES if os.name == "nt" else None


def folder_entries(folder: Path, accepts: Callable[[Path], bool]) -> list[FolderEntry]:
    if folder == ALL_DRIVES:
        return [FolderEntry(Path(drive), True) for drive in os.listdrives()]
    try:
        visible = [child for child in folder.iterdir() if not _is_hidden(child)]
    except OSError:
        return []
    folders = [FolderEntry(child, True) for child in _by_name(visible) if child.is_dir()]
    files = [FolderEntry(child, False) for child in _by_name(visible)
             if child.is_file() and accepts(child)]
    return folders + files


def _is_hidden(path: Path) -> bool:
    if path.name.startswith("."):
        return True
    try:
        attributes = getattr(path.lstat(), "st_file_attributes", 0)
    except OSError:
        return True
    return bool(attributes & stat.FILE_ATTRIBUTE_HIDDEN)


def _by_name(paths: list[Path]) -> list[Path]:
    return sorted(paths, key=lambda path: path.name.casefold())
