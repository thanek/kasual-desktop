"""What the Epic Games Launcher has installed, and which of its games an executable belongs to."""

import json
import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path, PureWindowsPath
from typing import Any

from domain.provisioning.epic_games import EpicInstall

logger = logging.getLogger(__name__)

_GAME_CATEGORY = "games"


@dataclass(frozen=True)
class InstalledInFolder:
    install: EpicInstall
    folder:  PureWindowsPath | None


def manifests_dir() -> Path:
    program_data = Path(os.environ.get("ProgramData") or r"C:\ProgramData")
    return program_data / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"


def epic_installs(manifests: Path) -> list[InstalledInFolder]:
    found = (_read_install(manifest) for manifest in sorted(manifests.glob("*.item")))
    return [install for install in found if install is not None]


def epic_app_name_of(exe_path: str) -> str | None:
    manifests = manifests_dir()
    try:
        changed_at = manifests.stat().st_mtime_ns
    except OSError:
        return None
    folders = PureWindowsPath(exe_path).parents
    return next((installed.install.app_name for installed in _installs_as_of(manifests, changed_at)
                 if installed.folder in folders and installed.install.is_playable_game), None)


@lru_cache(maxsize=1)
def _installs_as_of(manifests: Path, _changed_at: int) -> list[InstalledInFolder]:
    return epic_installs(manifests)


def _read_install(manifest: Path) -> InstalledInFolder | None:
    try:
        record = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        logger.warning("Reading %s failed: %s", manifest, exc)
        return None
    if not isinstance(record, Mapping):
        return None
    app_name, title = _text(record, "AppName"), _text(record, "DisplayName").strip()
    if not app_name or not title:
        return None
    categories = record.get("AppCategories")
    location = _text(record, "InstallLocation")
    return InstalledInFolder(
        EpicInstall(
            app_name=app_name,
            namespace=_text(record, "CatalogNamespace"),
            catalog_item_id=_text(record, "CatalogItemId"),
            title=title,
            main_app_name=_text(record, "MainGameAppName"),
            is_game=isinstance(categories, list) and _GAME_CATEGORY in categories,
            is_complete=not record.get("bIsIncompleteInstall"),
        ),
        PureWindowsPath(location) if location else None,
    )


def _text(record: Mapping[str, Any], field: str) -> str:
    value = record.get(field)
    return value if isinstance(value, str) else ""
