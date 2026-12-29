"""What the system knows of a running process: /proc on Linux, psutil on Windows."""

import os
import signal
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path


def _contains(command_line: Sequence[str], wanted: Sequence[str]) -> bool:
    width = len(wanted)
    return any(tuple(command_line[start:start + width]) == tuple(wanted)
               for start in range(len(command_line) - width + 1))


if sys.platform == 'win32':
    import psutil

    def is_alive(pid: int) -> bool:
        return psutil.pid_exists(pid)

    def environment(pid: int) -> dict[str, str]:
        return psutil.Process(pid).environ()

    def arguments(pid: int) -> list[str]:
        return psutil.Process(pid).cmdline()

    def working_dir(pid: int) -> str:
        return psutil.Process(pid).cwd()

    def parent(pid: int) -> int | None:
        try:
            return psutil.Process(pid).ppid()
        except psutil.Error:
            return None

    def running_with(*wanted: str) -> list[int]:
        return [process.pid for process in psutil.process_iter(['cmdline'])
                if _contains(process.info['cmdline'] or [], wanted)]

    def ask_to_exit(pid: int) -> None:
        try:
            psutil.Process(pid).terminate()
        except psutil.NoSuchProcess:
            pass

    force_to_exit = ask_to_exit
    is_running = is_alive

    def children_by_parent() -> dict[int, list[int]]:
        children: dict[int, list[int]] = {}
        for process in psutil.process_iter(['ppid']):
            children.setdefault(process.info['ppid'], []).append(process.pid)
        return children

    def named(name: str) -> list[int]:
        executable = f'{name}.exe'
        return [process.pid for process in psutil.process_iter(['name'])
                if (process.info['name'] or '').lower() == executable]

    def steam_app_id(pid: int) -> str:
        try:
            return environment(pid).get('STEAMAPPID', '')
        except (psutil.Error, OSError):
            return ''

    def launched_by_steam(appid: str) -> list[int]:
        return [pid for pid in psutil.pids() if steam_app_id(pid) == appid]
else:
    def is_alive(pid: int) -> bool:
        return os.path.isdir(f'/proc/{pid}')

    def environment(pid: int) -> dict[str, str]:
        entries = Path(f'/proc/{pid}/environ').read_text(errors='replace').split('\0')
        return dict(entry.split('=', 1) for entry in entries if '=' in entry)

    def arguments(pid: int) -> list[str]:
        return Path(f'/proc/{pid}/cmdline').read_bytes().decode().split('\0')

    def working_dir(pid: int) -> str:
        return os.readlink(f'/proc/{pid}/cwd')

    def parent(pid: int) -> int | None:
        try:
            after_the_command = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        except OSError:
            return None
        return int(after_the_command[1])

    def started_at(pid: int) -> float | None:
        try:
            after_the_command = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        except OSError:
            return None
        return _booted_at() + int(after_the_command[19]) / os.sysconf('SC_CLK_TCK')

    def _booted_at() -> int:
        return next(int(line.split()[1]) for line in Path('/proc/stat').read_text().splitlines()
                    if line.startswith('btime '))

    def running_with(*wanted: str) -> list[int]:
        found = []
        for entry in os.listdir('/proc'):
            if not entry.isdigit():
                continue
            try:
                command_line = arguments(int(entry))
            except (OSError, UnicodeDecodeError):
                continue
            if _contains(command_line, wanted):
                found.append(int(entry))
        return found

    def ask_to_exit(pid: int) -> None:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    def is_running(pid: int) -> bool:
        try:
            return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0] != 'Z'
        except (OSError, IndexError):
            return False

    def children_by_parent() -> dict[int, list[int]]:
        children: dict[int, list[int]] = {}
        for entry in os.listdir('/proc'):
            if entry.isdigit() and (above := parent(int(entry))) is not None:
                children.setdefault(above, []).append(int(entry))
        return children

    def force_to_exit(pid: int) -> None:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def _pgrep(*arguments: str) -> list[int]:
        found = subprocess.run(['pgrep', *arguments], capture_output=True, text=True)
        return [int(line) for line in found.stdout.split()]

    def named(name: str) -> list[int]:
        return _pgrep('-x', name)

    def launched_by_steam(appid: str) -> list[int]:
        return _pgrep('-f', f'/reaper SteamLaunch AppId={appid} ')
