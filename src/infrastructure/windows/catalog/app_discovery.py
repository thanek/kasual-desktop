"""The apps recommended on Windows: the bundled ones, streaming and the game stores."""

import logging
import shutil
import sys
from dataclasses import replace
from pathlib import Path

from domain.catalog.app import App
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import web_kiosk_candidates
from domain.provisioning.heroic_games import HEROIC_FULLSCREEN
from domain.provisioning.ports import AppDiscovery
from domain.provisioning.steam_games import STEAM_IN_BIG_PICTURE
from infrastructure.windows.store_clients import store_client

logger = logging.getLogger(__name__)

_STORES_IN_CONTROLLER_UI = (("steam", STEAM_IN_BIG_PICTURE), ("heroic", HEROIC_FULLSCREEN))


def _store_candidates() -> list[CandidateApp]:
    return [CandidateApp(key=key, app=app, order=order, default_selected=True)
            for order, (key, app) in enumerate(_STORES_IN_CONTROLLER_UI)
            if store_client(app.command) is not None]


# Bundled Kasual apps shipped in the repo's apps/ dir (the Windows analogue of the
# Linux .sh launchers): name, script path under <root>/apps/, glyph, colour.
_BUILTINS = [
    ("files",   "File Browser", "file_browser/src/file_browser.py", "fa5s.folder-open", "#5e81ac"),
]


def _windowless_python() -> str:
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return str(pythonw if pythonw.exists() else sys.executable)


def builtin_candidates() -> list[CandidateApp]:
    """The bundled apps (File Browser), always offered at onboarding
    (mirrors Linux 'bundled launchers are always offered').

    Launched via the running interpreter's ``pythonw`` (the venv, so PyQt6
    resolves) on their ``.py`` — no console window, no launcher file. The repo path
    is used for now; a future installer can re-provision from its install location."""
    from infrastructure.common.bundled import project_root
    root = project_root()
    python = _windowless_python()

    out: list[CandidateApp] = []
    for order, (key, name, rel, icon, color) in enumerate(_BUILTINS):
        script = root / "apps" / rel
        if not script.exists():
            logger.warning("Bundled app script missing: %s", script)
            continue
        out.append(CandidateApp(
            key=key, order=order, default_selected=True,
            app=App(name=name, command=python, args=(str(script),), icon=icon, color=color),
        ))
    return out


def _default_candidates() -> list[CandidateApp]:
    """Minimal seeds used when there is nothing else to recommend."""
    return [
        CandidateApp(
            key="settings", order=0, default_selected=True,
            # No wm_class: SystemSettings windows are filtered from enumeration
            # (a suspended UWP lingers in the background), so the tile never
            # reads as running — launching always re-opens via ms-settings:.
            app=App(name="Settings", command="ms-settings:", color="#2e3440"),
        ),
        CandidateApp(
            key="browser", order=1, default_selected=True,
            app=App(name="Browser", command="msedge", color="#5e81ac"),
        ),
    ]


class WindowsAppDiscovery(AppDiscovery):
    """The Windows port of `AppDiscovery`.

    Its extras replace the cross-platform `starter_candidates` baseline, whose
    bundled entries use ``.sh`` scripts that don't resolve here.
    """

    def runs_the_web_kiosk(self) -> bool:
        from kasual_kit.firefox_on_windows import firefox_takes_the_pad
        return firefox_takes_the_pad()

    def is_available(self, command: str) -> bool:
        # PATH-resolvable binaries (msedge via App Paths registry key resolves
        # through `shutil.which` on Windows since 3.11). Protocol schemes are
        # always "available" — we can't reliably check them without launching.
        if not command:
            return False
        if shutil.which(command):
            return True
        if command.startswith("ms-") and command.endswith(":"):
            return True
        p = Path(command)
        if command.lower().endswith(".lnk") and p.exists():
            return True
        return p.is_file() and p.exists()

    def system_icon(self, names: tuple[str, ...]) -> str | None:
        # Windows has no system-wide icon theme. Tile icons fall back to the
        # bundled Font Awesome glyph.
        return None

    def _web_kiosk_candidates(self) -> list[CandidateApp]:
        if not self.runs_the_web_kiosk():
            return []
        from infrastructure.common.bundled import project_root
        return web_kiosk_candidates(
            self, _windowless_python(), (str(project_root() / "apps" / "web" / "web.py"),))

    def extra_candidates(self) -> list[CandidateApp]:
        recommended = [*_store_candidates(), *self._web_kiosk_candidates(), *builtin_candidates()]
        return [replace(candidate, order=order)
                for order, candidate in enumerate(recommended or _default_candidates())]
