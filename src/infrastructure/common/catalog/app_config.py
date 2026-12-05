"""Load Kasual app definitions from freedesktop ``.desktop`` files.

Apps live in ``$XDG_CONFIG_HOME/kasual-desktop/apps/*.desktop`` (defaulting to
``~/.config/...``). This module is the *adapter*: it finds the files, parses the
INI bytes with ``configparser`` and feeds raw ``[Desktop Entry]`` mappings to
:meth:`domain.app.App.from_desktop_entry`, which owns the freedesktop→App rules.

Intentionally Qt-free: ``load_apps()`` runs before the ``QApplication`` exists
(see ``main.py``), so themed-icon resolution is deferred to the TileBar.
"""

import configparser
import logging
import os
from dataclasses import replace
from pathlib import Path

from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.input.vocabulary import Trigger
from domain.menu.ports import TileSettingsStore, TileOrderStore
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import with_bundled_identity
from domain.provisioning.ports import AppProvisioning, PinnedApps

logger = logging.getLogger(__name__)


def config_root() -> Path:
    """Kasual Desktop's config directory, per OS.

    ``KD_CONFIG_DIR``, when set, *is* the directory (not a parent to append to).
    Otherwise Windows → ``%APPDATA%\\kasual-desktop``; elsewhere →
    ``$XDG_CONFIG_HOME/kasual-desktop`` (defaulting to ``~/.config``). The
    ``.desktop`` catalog format itself is plain INI and identical on both."""
    override = os.environ.get("KD_CONFIG_DIR")
    if override:
        return Path(override)
    if os.name == "nt":
        base = os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / "kasual-desktop"


def apps_dir() -> Path:
    """Directory holding the app ``.desktop`` files."""
    return config_root() / "apps"


def provisioned_marker() -> Path:
    """The first-run provisioning marker (``<config>/.provisioned``)."""
    return config_root() / ".provisioned"


def load_apps() -> AppCatalog:
    """Return the :class:`AppCatalog` built from the ``.desktop`` files in :func:`apps_dir`.

    A malformed or hidden entry is skipped rather than aborting the whole load.
    A missing directory yields an empty catalog — creating it is provisioning's
    job (see :class:`DesktopAppProvisioning`).
    """
    directory = apps_dir()
    if not directory.is_dir():
        logger.info("Apps dir %s missing — empty catalog", directory)
        return AppCatalog()

    logger.info("Loading apps from %s", directory)
    entries: list[tuple[int, str, App]] = []
    for path in directory.glob("*.desktop"):
        try:
            parsed = _parse_desktop(path)
        except Exception as exc:
            logger.warning("Skipping %s: %s", path.name, exc)
            continue
        if parsed is None:
            continue
        order, app = parsed
        entries.append((order, path.name,
                        replace(with_bundled_identity(app), id=path.stem)))

    catalog = AppCatalog.from_entries(entries)
    logger.info("Loaded %d app(s)", len(catalog))
    return catalog


def _parse_desktop(path: Path) -> "tuple[int, App] | None":
    """Read one ``.desktop`` file and hand its ``[Desktop Entry]`` to the domain.

    The configparser mechanics live here; the mapping rules live in the domain
    factory. Returns its ``(order, app) | None``; may raise on a malformed entry.
    """
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # .desktop keys are case-sensitive
    parser.read(path, encoding="utf-8")

    if not parser.has_section("Desktop Entry"):
        return None
    return App.from_desktop_entry(dict(parser["Desktop Entry"]))


class DesktopAppProvisioning(AppProvisioning, PinnedApps):
    """Seed the user's app catalog by writing ``.desktop`` files + a marker.

    The write side of the app-loading seam: just as :func:`load_apps` reads the
    files and hands raw mappings to the domain, this takes the domain's
    :meth:`App.to_desktop_entry` mapping and does the ``configparser`` I/O. The
    marker (``<config>/.provisioned``) records that first-run happened, so it is
    keyed on intent — not on whether any apps were actually written.
    """

    def is_provisioned(self) -> bool:
        return provisioned_marker().exists()

    def provision(self, candidates: list[CandidateApp]) -> None:
        directory = apps_dir()
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            logger.error("Cannot create apps dir %s: %s", directory, exc)
            return

        for candidate in candidates:
            path = directory / f"{candidate.key}.desktop"
            try:
                _write_desktop(path, candidate.app.to_desktop_entry(candidate.order))
            except OSError as exc:
                # One failed write must not abort the rest (mirrors load_apps).
                logger.error("Cannot write %s: %s", path, exc)

        try:
            provisioned_marker().touch()
        except OSError as exc:
            logger.error("Cannot create provisioning marker: %s", exc)


    def append(self, candidate: CandidateApp) -> App | None:
        directory = apps_dir()
        try:
            directory.mkdir(parents=True, exist_ok=True)
            path = free_desktop_path(directory, candidate.key)
            _write_desktop(path, candidate.app.to_desktop_entry(next_order(directory)))
        except OSError as exc:
            logger.error("Cannot add %s: %s", candidate.key, exc)
            return None
        logger.info("Added %r as %s", candidate.app.name, path.name)
        return replace(candidate.app, id=path.stem)

    def remove(self, app: App) -> None:
        path = apps_dir() / f"{app.id}.desktop"
        try:
            path.unlink()
            logger.info("Removed %s", path.name)
        except OSError as exc:
            logger.error("Cannot remove %s: %s", path, exc)


def next_order(directory: Path) -> int:
    orders = [
        int(value)
        for path in directory.glob("*.desktop")
        for value in [(_desktop_entry(path) or {}).get("X-Kasual-Order")]
        if value is not None and value.lstrip("-").isdigit()
    ]
    return max(orders, default=-1) + 1


def free_desktop_path(directory: Path, base: str) -> Path:
    path = directory / f"{base}.desktop"
    suffix = 2
    while path.exists():
        path = directory / f"{base}-{suffix}.desktop"
        suffix += 1
    return path


def _desktop_entry(path: Path) -> dict[str, str] | None:
    try:
        parser = configparser.RawConfigParser()
        parser.optionxform = str
        parser.read(path, encoding="utf-8")
    except (OSError, configparser.Error):
        return None
    if not parser.has_section("Desktop Entry"):
        return None
    return dict(parser["Desktop Entry"])


class DesktopTileOrderStore(TileOrderStore):
    """Persist a tile reorder by rewriting ``X-Kasual-Order`` in the ``.desktop`` files.

    Renumbers every file's order sequentially (rather than just exchanging two
    values) so it stays unambiguous even if files previously shared a value.
    """

    def swap(self, i: int, j: int) -> None:
        ordered = _ordered_desktop_paths()
        if not (0 <= i < len(ordered) and 0 <= j < len(ordered)):
            logger.warning("Tile order swap out of range: %d/%d of %d", i, j, len(ordered))
            return
        ordered[i], ordered[j] = ordered[j], ordered[i]
        for new_order, path in enumerate(ordered):
            try:
                _rewrite_key(path, "X-Kasual-Order", str(new_order))
            except OSError as exc:
                # One failed write must not abort the rest (mirrors load_apps/provision).
                logger.error("Cannot rewrite order in %s: %s", path, exc)


class DesktopTileSettingsStore(TileSettingsStore):
    """Persist a tile's settings by rewriting keys in its ``.desktop`` file."""

    def set_color(self, index: int, color: str) -> None:
        ordered = _ordered_desktop_paths()
        if not (0 <= index < len(ordered)):
            logger.warning("Tile colour set out of range: %d of %d", index, len(ordered))
            return
        try:
            _rewrite_key(ordered[index], "X-Kasual-Color", color)
        except OSError as exc:
            logger.error("Cannot rewrite colour in %s: %s", ordered[index], exc)

    def set_recall_trigger(self, index: int, trigger: str) -> None:
        ordered = _ordered_desktop_paths()
        if not (0 <= index < len(ordered)):
            logger.warning("Tile recall trigger set out of range: %d of %d",
                           index, len(ordered))
            return
        path = ordered[index]
        try:
            if trigger == Trigger.CLICK:
                _remove_key(path, "X-Kasual-RecallMenuTrigger")
            else:
                _rewrite_key(path, "X-Kasual-RecallMenuTrigger", trigger)
        except OSError as exc:
            logger.error("Cannot rewrite recall trigger in %s: %s", path, exc)


def _ordered_desktop_paths() -> list[Path]:
    """The valid app ``.desktop`` files, in the catalog's render order.

    Applies the same filter (skip non-tiles/malformed) and ordering
    (``(X-Kasual-Order, filename)``) as :func:`load_apps` /
    :meth:`AppCatalog.from_entries`, so a position here matches a tile index.
    """
    directory = apps_dir()
    if not directory.is_dir():
        return []
    entries: list[tuple[int, Path]] = []
    for path in directory.glob("*.desktop"):
        try:
            parsed = _parse_desktop(path)
        except Exception as exc:
            logger.warning("Skipping %s: %s", path.name, exc)
            continue
        if parsed is None:
            continue
        order, _ = parsed
        entries.append((order, path))
    entries.sort(key=lambda e: (e[0], e[1].name))
    return [path for _, path in entries]


def _is_key_line(line: str, key: str) -> bool:
    """True if *line* assigns *key* (with or without surrounding spaces)."""
    stripped = line.strip()
    if not stripped.startswith(key):
        return False
    return stripped[len(key):].lstrip().startswith("=")


def _rewrite_key(path: Path, key: str, value: str) -> None:
    """Set *key* in *path* to *value*, preserving every other line.

    Replaces the existing assignment in place; if the key is absent, appends it (the
    files carry a single ``[Desktop Entry]`` section)."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    new_line = f"{key}={value}\n"
    out: list[str] = []
    replaced = False
    for line in lines:
        if _is_key_line(line, key):
            out.append(new_line)
            replaced = True
        else:
            out.append(line)
    if not replaced:
        if out and not out[-1].endswith("\n"):
            out[-1] += "\n"
        out.append(new_line)
    path.write_text("".join(out), encoding="utf-8")


def _remove_key(path: Path, key: str) -> None:
    """Drop every assignment of *key* from *path*, preserving every other line.

    Used to keep a default-valued setting out of the file (e.g.
    ``X-Kasual-RecallMenuTrigger`` left at the ``Trigger.CLICK`` default): the
    domain omits defaults when serialising, so the adapter mirrors that on a
    rewrite-by-edit. Idempotent — a key already absent is a no-op."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    out = [line for line in lines if not _is_key_line(line, key)]
    if len(out) == len(lines):
        return
    if out and not out[-1].endswith("\n"):
        out[-1] += "\n"
    path.write_text("".join(out), encoding="utf-8")


def _write_desktop(path: Path, entry: dict[str, str]) -> None:
    """Write one ``[Desktop Entry]`` mapping to *path* (mirror of _parse_desktop).

    Same ``configparser`` mechanics, case-sensitive keys, and a leading
    Kasual-Desktop comment header."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # .desktop keys are case-sensitive
    parser["Desktop Entry"] = entry
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("# Kasual Desktop app entry\n")
        parser.write(handle, space_around_delimiters=False)
