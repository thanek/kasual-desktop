"""What the system knows of a running process: /proc on Linux, psutil on Windows."""

import os
import signal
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
