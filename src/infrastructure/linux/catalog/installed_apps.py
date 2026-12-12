"""List installed freedesktop apps as add-app candidates — the Linux scanner.

The source behind the ``[＋]`` tile on Linux (an :class:`InstalledApps`): it walks
the XDG ``applications`` directories (same set as the icon/pin lookups), parses
each ``.desktop`` with the domain's freedesktop rules, and offers every visible
application tile as a :class:`CandidateApp`. The add-app use-case filters out the
already-pinned ones; the picker filters by name. Pure scanning — the file I/O is
here, the ``[Desktop Entry]`` → :class:`App` rules stay in the domain.
"""

import logging
import os
from pathlib import Path

from domain.catalog.app import App, ORDER_DEFAULT
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.ports import InstalledApps

from infrastructure.common.catalog.app_config import read_desktop_entry
from infrastructure.linux.catalog.app_pinning import _xdg_app_dirs

logger = logging.getLogger(__name__)


def _current_desktops() -> set[str]:
    """The running desktop environments (``$XDG_CURRENT_DESKTOP``, colon-list)."""
    return {d for d in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":") if d}


def _entry_list(value: str | None) -> set[str]:
    """Parse a freedesktop semicolon list (e.g. ``OnlyShowIn``) into a set."""
    return {p for p in (value or "").split(";") if p}


def _hidden_in_this_desktop(entry: dict[str, str]) -> bool:
    """Honor freedesktop ``OnlyShowIn``/``NotShowIn`` for the current desktop,
    so the add-app list isn't flooded with other desktops' control panels."""
    here = _current_desktops()
    only = _entry_list(entry.get("OnlyShowIn"))
    if only and not (here & only):
        return True
    return bool(here & _entry_list(entry.get("NotShowIn")))


class XdgInstalledApps(InstalledApps):
    """Scan the XDG ``applications`` dirs for installable app tiles."""

    def scan(self) -> list[CandidateApp]:
        # User dirs come first (see _xdg_app_dirs), so the first entry seen for a
        # given .desktop filename wins — a user override shadows the system copy.
        by_key: dict[str, CandidateApp] = {}
        for app_dir in _xdg_app_dirs():
            for path in sorted(Path(app_dir).glob("**/*.desktop")):
                key = path.stem
                if key in by_key:
                    continue
                candidate = self._candidate(path, key)
                if candidate is not None:
                    by_key[key] = candidate
        candidates = sorted(by_key.values(), key=lambda c: c.app.name.casefold())
        logger.info("Scanned %d installed app(s)", len(candidates))
        return candidates

    def _candidate(self, path: Path, key: str) -> CandidateApp | None:
        entry = read_desktop_entry(path)
        if entry is None or _hidden_in_this_desktop(entry):
            return None
        try:
            parsed = App.from_desktop_entry(entry)
        except ValueError:
            return None
        if parsed is None:
            return None
        _, app = parsed
        return CandidateApp(key=key, app=app, order=ORDER_DEFAULT, default_selected=False)
