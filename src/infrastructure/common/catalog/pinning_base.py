"""Shared base for the *Pin to menu* adapters across platforms.

Pinning turns a dynamic open-window tile into a configured app by writing a Kasual
app ``.desktop`` into the catalog directory. The *placement* mechanics — choosing
the next sort order, a unique filename, reading an entry back, and unpinning — are
identical on every platform and live here. Only how a window is resolved to a
launchable :class:`App` differs (Linux looks up the freedesktop ``.desktop``;
Windows derives it from the window's process), so each platform's adapter
subclasses this and implements :meth:`pin`.
"""

import logging
import re
from dataclasses import replace
from pathlib import Path

from domain.catalog.app import App
from domain.catalog.window import Window
from domain.menu.ports import AppPinning

from .app_config import (  # noqa: F401 (re-exported)
    _ordered_desktop_paths, read_desktop_entry, _write_desktop, apps_dir, free_desktop_path, next_order,
)

logger = logging.getLogger(__name__)


class AppPinningBase(AppPinning):
    """Platform-neutral placement/unpin mechanics; subclasses implement ``pin``."""

    def pin(self, window: Window) -> App | None:  # pragma: no cover - abstract
        raise NotImplementedError

    def unpin(self, index: int) -> None:
        ordered = _ordered_desktop_paths()
        if not (0 <= index < len(ordered)):
            logger.warning("Unpin out of range: %d of %d", index, len(ordered))
            return
        path = ordered[index]
        try:
            path.unlink()
            logger.info("Unpinned %s", path.name)
        except OSError as exc:
            logger.error("Unpin: cannot delete %s: %s", path, exc)

    def _persist(self, window: Window, app: App) -> App | None:
        """Write *app* as a pinned tile in the catalog directory; return *app*
        on success, None on I/O failure.

        The shared tail of a platform pin, called by subclasses once they've
        resolved *app* from the window, so the placement mechanics stay in one
        place.
        """
        directory = apps_dir()
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            logger.error("Pin: cannot create apps dir %s: %s", directory, exc)
            return None

        order = next_order(directory)
        path = self._unique_path(directory, window, app)
        try:
            _write_desktop(path, app.to_desktop_entry(order))
        except OSError as exc:
            logger.error("Pin: cannot write %s: %s", path, exc)
            return None

        logger.info("Pinned %r to %s", app.name, path.name)
        return replace(app, id=path.stem)

    # ── Placement / filename ─────────────────────────────────────────────────

    @staticmethod
    def _unique_path(directory: Path, window: Window, app: App) -> Path:
        return free_desktop_path(
            directory, _slugify(window.resource_class or window.desktop_file or app.name) or "app")

    _read_entry = staticmethod(read_desktop_entry)


_SLUG_STRIP = re.compile(r"[^a-z0-9._-]+")


def _strip_desktop_suffix(name: str) -> str:
    """Drop a trailing ``.desktop`` (but keep dotted app-ids like org.kde.konsole)."""
    return name[: -len(".desktop")] if name.endswith(".desktop") else name


def _slugify(text: str) -> str:
    """A filesystem-safe lowercase slug for the ``.desktop`` filename.

    Keeps inner dots so a reverse-DNS app-id stays intact (``org.kde.konsole`` →
    ``org.kde.konsole.desktop``); only a trailing ``.desktop`` is stripped.
    """
    text = _strip_desktop_suffix(text.strip().lower())
    return _SLUG_STRIP.sub("-", text).strip("-")
