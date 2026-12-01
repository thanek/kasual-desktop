"""Which Kasual Desktop a run tests: the one in this repository, or the installed package."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from tests.behavioral.harness import kd_client

REPO_ROOT = Path(__file__).resolve().parents[3]
INSTALLED_ROOT = Path('/usr/share/kasual-desktop')


@dataclass(frozen=True)
class Product:
    root: Path

    @property
    def is_installed(self) -> bool:
        return self.root == INSTALLED_ROOT

    @property
    def bridge(self) -> Path:
        return self.root / 'apps' / 'vod' / 'kasual_desktop_bridge.py'

    @property
    def version(self) -> str:
        baked = self.root / 'src' / '_version.txt'
        return baked.read_text().strip() if baked.is_file() else repo_version()


REPO = Product(REPO_ROOT)
INSTALLED = Product(INSTALLED_ROOT)


def under_test() -> Product | None:
    pid = kd_client.running_pid()
    if pid is None:
        return None
    arguments = Path(f'/proc/{pid}/cmdline').read_bytes().decode().split('\0')
    script = next(argument for argument in arguments if argument.endswith('main.py'))
    working_dir = os.readlink(f'/proc/{pid}/cwd')
    return Product(Path(working_dir, script).resolve().parents[1])


def repo_version() -> str:
    described = subprocess.run(['git', 'describe', '--tags'], cwd=REPO_ROOT,
                               capture_output=True, text=True)
    return described.stdout.strip().removeprefix('v')
