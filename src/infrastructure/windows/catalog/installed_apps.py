"""List the apps in the Start Menu as add-app candidates — the Windows scanner.

A candidate's ``command`` is its ``.lnk`` shortcut and its ``wm_class`` the target's
exe basename, so the tile matches the app's running window.
"""

import base64
import logging
import os
import re
import subprocess
from pathlib import Path

from domain.catalog.app import App, ORDER_DEFAULT
from domain.input.vocabulary import GlobalTrigger
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.ports import InstalledApps
from domain.provisioning.steam_games import STEAM_IN_BIG_PICTURE
from infrastructure.windows.own_interpreter import runs_on_our_interpreter

logger = logging.getLogger(__name__)

# Shortcut display-names that are not apps.
_SKIP_NAME = re.compile(
    r"uninstall|deinstal|odinstaluj|\busuń\b|podręcznik|\bfaq\b|"
    r"read\s*me|help|manual|documentation|\bdocs\b|website|"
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


class StartMenuApps(InstalledApps):
    def scan(self) -> list[CandidateApp]:
        most_prominent: dict[str, tuple[int, str, str]] = {}
        for name, lnk, target in _scan_start_menu():
            if not _is_an_app(name, lnk, target):
                continue
            program = _program_name(target)
            depth = _depth(lnk)
            if program not in most_prominent or depth < most_prominent[program][0]:
                most_prominent[program] = (depth, name, lnk)
        candidates = [_candidate(name, lnk, program)
                      for program, (_, name, lnk) in most_prominent.items()]
        logger.info("Found %d app(s) in the Start Menu", len(candidates))
        return sorted(candidates, key=lambda c: c.app.name.casefold())


def _is_an_app(name: str, lnk: str, target: str) -> bool:
    if _SKIP_NAME.search(name) or _SKIP_FOLDER.search(lnk):
        return False
    if not target.lower().endswith(".exe") or runs_on_our_interpreter(target):
        return False
    program = _program_name(target)
    return bool(program) and program not in _SKIP_TARGET


def _program_name(target: str) -> str:
    return os.path.splitext(os.path.basename(target))[0].lower()


def _candidate(name: str, lnk: str, program: str) -> CandidateApp:
    leaves_home = program == STEAM_IN_BIG_PICTURE.command
    app = App(name=name, command=lnk, wm_class=program,
              recall_menu_trigger=GlobalTrigger.LEAVING_HOME if leaves_home
              else GlobalTrigger.NOT_CHOSEN)
    return CandidateApp(key=_slug(name) or program, app=app,
                        order=ORDER_DEFAULT, default_selected=False)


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
