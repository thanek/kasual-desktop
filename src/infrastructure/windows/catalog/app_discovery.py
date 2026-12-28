"""Discover installed apps by scanning the Start Menu — first-run onboarding source.

Walks the all-users and per-user Start Menu for ``.lnk`` shortcuts, resolves each
to its target (one batched PowerShell/WScript.Shell call — no pywin32), curates
out the noise (uninstallers, help/website links, duplicates by target), and builds
a short, screen-friendly list of :class:`CandidateApp` for the onboarding picker.

Each candidate's ``command`` is the ``.lnk`` path (WindowsAppManager launches it
via the shell) and its ``wm_class`` is the target's exe basename, so the resulting
tile matches its running window (reads as running, restores instead of duplicating).
"""

import base64
import logging
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from domain.catalog.app import App
from domain.catalog.game_heuristic import looks_like_game
from domain.input.vocabulary import GlobalTrigger
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import web_kiosk_candidates
from domain.provisioning.heroic_games import HEROIC_FULLSCREEN
from domain.provisioning.ports import AppDiscovery
from domain.provisioning.steam_games import STEAM_IN_BIG_PICTURE
from infrastructure.windows.own_interpreter import runs_on_our_interpreter
from infrastructure.windows.store_clients import store_client

logger = logging.getLogger(__name__)

_CONTROLLER_UI_OF_STORES = (STEAM_IN_BIG_PICTURE, HEROIC_FULLSCREEN)

# Shortcut display-names that are not apps.
_SKIP_NAME = re.compile(
    r"uninstall|deinstal|read\s*me|help|manual|documentation|\bdocs\b|website|"
    r"home\s*page|on the web|release notes|changelog|licen[cs]e|repair|modify|"
    r"report a|feedback|getting started|what's new|examples?",
    re.IGNORECASE,
)
# Target exe basenames that are installers/system noise, never app tiles.
_SKIP_TARGET = frozenset({
    "unins000", "uninstall", "setup", "install", "installer", "update", "updater",
    "rundll32", "regsvr32", "msiexec", "control", "cmd", "powershell", "private_browsing",
})
# Start Menu subfolders that hold system/admin tools, not user apps.
_SKIP_FOLDER = re.compile(
    r"\\(Administrative Tools|System Tools|Accessibility|Windows PowerShell|"
    r"Windows Administrative Tools|Windows System)\\",
    re.IGNORECASE,
)

# Resolve every Start Menu shortcut's target in one PowerShell pass.
_PS_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$sh = New-Object -ComObject WScript.Shell
$dirs = @(
    (Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs'),
    (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs')
)
foreach ($d in $dirs) {
    if (Test-Path -LiteralPath $d) {
        Get-ChildItem -LiteralPath $d -Recurse -Filter *.lnk -File -ErrorAction SilentlyContinue | ForEach-Object {
            $t = ''
            try { $t = $sh.CreateShortcut($_.FullName).TargetPath } catch {}
            [Console]::Out.WriteLine($_.BaseName + "`t" + $_.FullName + "`t" + $t)
        }
    }
}
"""


def discover_candidates(limit: int | None = None) -> list[CandidateApp]:
    """Curated starter candidates discovered from the Start Menu (may be empty).

    All curated apps are listed (the onboarding picker scrolls); games / known
    gaming launchers are pre-selected and sorted first, then the rest by prominence
    (top-level shortcut first) and name. ``limit`` caps the count if given.
    """
    rows = _scan_start_menu()
    if not rows:
        logger.info("Start Menu scan found no shortcuts")
        return []

    by_target: dict[str, tuple[int, str, str]] = {}  # target_basename -> (depth, name, lnk)
    for name, lnk, target in rows:
        if _SKIP_NAME.search(name) or _SKIP_FOLDER.search(lnk):
            continue
        if not target.lower().endswith(".exe") or runs_on_our_interpreter(target):
            continue
        base = os.path.splitext(os.path.basename(target))[0].lower()
        if not base or base in _SKIP_TARGET:
            continue
        depth = _depth(lnk)
        prev = by_target.get(base)
        # Keep the shallowest (most prominent) shortcut for a given target.
        if prev is None or depth < prev[0]:
            by_target[base] = (depth, name, lnk)

    # Build apps, flag games, and order: games first, then prominence, then name.
    entries = [
        (_tile_for(name, lnk, base), depth, base)
        for base, (depth, name, lnk) in by_target.items()
    ]
    entries.sort(key=lambda e: (not looks_like_game(e[0]), e[1], e[0].name.lower()))
    if limit is not None:
        entries = entries[:limit]

    candidates = [
        CandidateApp(
            key=_slug(app.name) or base,
            order=i,
            default_selected=looks_like_game(app),
            app=app,
        )
        for i, (app, _depth_, base) in enumerate(entries)
    ]
    n_games = sum(c.default_selected for c in candidates)
    logger.info("Discovered %d candidate app(s) from Start Menu (%d pre-selected as games)",
                len(candidates), n_games)
    return candidates


def _tile_for(name: str, lnk: str, target: str) -> App:
    store = next((app for app in _CONTROLLER_UI_OF_STORES if app.command == target), None)
    if store is not None and store_client(store.command) is not None:
        return store
    return App(name=name, command=lnk, wm_class=target,
               recall_menu_trigger=GlobalTrigger.LEAVING_HOME if target == STEAM_IN_BIG_PICTURE.command
               else GlobalTrigger.NOT_CHOSEN)


# Bundled Kasual apps shipped in the repo's apps/ dir (the Windows analogue of the
# Linux .sh launchers): name, script path under <root>/apps/, glyph, colour.
_BUILTINS = [
    ("files",   "File Browser", "file_browser/src/file_browser.py", "fa5s.folder-open", "#5e81ac"),
    ("youtube", "YouTube",      "yt/src/yt.py",                     "fa5b.youtube",     "#c0392b"),
]


def _windowless_python() -> str:
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return str(pythonw if pythonw.exists() else sys.executable)


def builtin_candidates() -> list[CandidateApp]:
    """The bundled apps (File Browser, YouTube), always offered at onboarding
    (mirrors Linux 'bundled launchers are always offered').

    Launched via the running interpreter's ``pythonw`` (the venv, so PyQt6/WebEngine
    resolve) on their ``.py`` — no console window, no launcher file. The repo path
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
    """Minimal seeds used when both the bundled apps and the Start Menu scan
    turn up nothing (e.g. a fresh Windows image with no shortcuts)."""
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


def _scan_start_menu() -> list[tuple[str, str, str]]:
    """Return (name, lnk_path, target_path) for every Start Menu shortcut."""
    encoded = base64.b64encode(_PS_SCRIPT.encode("utf-16-le")).decode("ascii")
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True, timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception as exc:
        logger.warning("Start Menu scan failed: %s", exc)
        return []
    out = proc.stdout.decode("utf-8", errors="replace")
    rows: list[tuple[str, str, str]] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[0].strip():
            rows.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
    return rows


def _depth(lnk_path: str) -> int:
    """How deep under a 'Programs' folder the shortcut sits (top-level = 0)."""
    parts = Path(lnk_path).parts
    try:
        i = max(idx for idx, p in enumerate(parts) if p.lower() == "programs")
    except ValueError:
        return 99
    return len(parts) - i - 2  # parts after Programs, excluding the file itself


_SLUG_STRIP = re.compile(r"[^a-z0-9._-]+")


def _slug(text: str) -> str:
    return _SLUG_STRIP.sub("-", text.strip().lower()).strip("-")


class WindowsAppDiscovery(AppDiscovery):
    """The Windows port of `AppDiscovery` — Start Menu + PATH detection.

    Backs availability filtering (PATH-resolvable apps, absolute paths,
    ``.lnk`` shortcuts) and the Windows "extras": bundled Python apps then the
    curated Start Menu scan, falling back to Settings + Edge on a fresh image
    with nothing to scan. No icon theme is consulted — Windows has no
    freedesktop convention, so tiles use the bundled glyphs. This extras list
    replaces the cross-platform `starter_candidates` baseline, whose bundled
    entries use ``.sh`` scripts that don't resolve here.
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
        from dataclasses import replace
        ours = builtin_candidates() + self._web_kiosk_candidates()
        combined = ours + [found for found in discover_candidates()
                           if not any(own.makes_redundant(found.app) for own in ours)]
        if not combined:
            combined = _default_candidates()
        # Renumber by list position so order is unique and matches onboarding's
        # display order (the Start Menu scan already sorts games first).
        return [replace(c, order=i) for i, c in enumerate(combined)]
