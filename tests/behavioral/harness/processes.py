"""What the system knows of a running process: /proc on Linux, psutil on Windows."""

import os
import sys
from pathlib import Path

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
