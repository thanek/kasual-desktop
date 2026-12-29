from __future__ import annotations

import os
import re
import time
from datetime import datetime
from pathlib import Path

from tests.behavioral.harness import processes
from tests.behavioral.harness.report import report
from tests.behavioral.harness.session import Session

CONTROLLER_LOG = Path.home() / '.steam' / 'steam' / 'logs' / 'controller.txt'
DEVICES = Path('/dev/input')

_STAMP = re.compile(r'^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\]')
_STAMP_FORMAT = '%Y-%m-%d %H:%M:%S'
_FOUND = re.compile(r'Local Device Found.*?Product: +([^\n]*)', re.DOTALL)


def explain_a_pad_steam_ignores(session: Session) -> None:
    snapshot = _snapshot()
    session.record('steam_controllers', [snapshot])
    _report_snapshot(snapshot)


def lines_since(log: str, moment: float) -> str:
    lines = log.splitlines()
    for index, line in enumerate(lines):
        stamp = _STAMP.match(line)
        if stamp and datetime.strptime(stamp[1], _STAMP_FORMAT).timestamp() >= int(moment):
            return '\n'.join(lines[index:])
    return ''


def controllers_found(log: str) -> list[str]:
    return [product.strip() for product in _FOUND.findall(log)]


def _report_snapshot(snapshot: dict) -> None:
    report('controllers Steam found since it started', 'INFO',
           ', '.join(controllers_found(snapshot['controller_log'])) or 'none')
    for device in snapshot['devices']:
        report(f'{device["path"]} ({device["name"]})', 'INFO',
               f'readable={device["readable"]} writable={device["writable"]} '
               f'access set at {device["access_set_at"]}, open in {device["open_in"] or "nothing"}')


def _snapshot() -> dict:
    started_at = _steam_started_at()
    holders, unreadable = _holders_of_devices()
    return {
        'at': time.time(),
        'steam_started_at': started_at,
        'controller_log': _log_since(started_at) if started_at else '',
        'devices': [_device(path, holders.get(str(path), []))
                    for path in sorted(DEVICES.glob('event*'))],
        'steam_processes_with_unreadable_files': unreadable,
    }


def _device(path: Path, open_in: list[str]) -> dict:
    return {
        'path': str(path),
        'name': _read(Path('/sys/class/input') / path.name / 'device' / 'name').strip(),
        'mode': oct(path.stat().st_mode & 0o777),
        'readable': os.access(path, os.R_OK),
        'writable': os.access(path, os.W_OK),
        'access_set_at': datetime.fromtimestamp(path.stat().st_ctime).isoformat(' '),
        'open_in': open_in,
    }


def _holders_of_devices() -> tuple[dict[str, list[str]], list[str]]:
    holders: dict[str, list[str]] = {}
    unreadable = []
    for process in Path('/proc').glob('[0-9]*'):
        holder = f'{_read(process / "comm").strip()} ({process.name})'
        try:
            targets = {_target(link) for link in (process / 'fd').iterdir()}
        except OSError:
            if holder.startswith('steam'):
                unreadable.append(holder)
            continue
        for target in targets:
            if target.startswith(f'{DEVICES}/'):
                holders.setdefault(target, []).append(holder)
    return holders, unreadable


def _target(link: Path) -> str:
    try:
        return os.readlink(link)
    except OSError:
        return ''


def _steam_started_at() -> float | None:
    started = [moment for pid in processes.named('steam')
               if (moment := processes.started_at(pid)) is not None]
    return min(started, default=None)


def _log_since(moment: float) -> str:
    return lines_since(_read(CONTROLLER_LOG), moment)


def _read(path: Path) -> str:
    try:
        return path.read_text(errors='replace')
    except OSError:
        return ''
