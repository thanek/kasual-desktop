"""Which Kasual Desktop a run tests: the one in this repository, or the installed package."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from tests.behavioral.harness import kd_client, processes

REPO_ROOT = Path(__file__).resolve().parents[3]
INSTALLED_ROOT = Path('/usr/share/kasual-desktop')


@dataclass(frozen=True)
class Product:
    root: Path

    @property
    def is_installed(self) -> bool:
        return self.root == INSTALLED_ROOT

    @property
    def version(self) -> str:
        baked = self.root / 'src' / '_version.txt'
        return baked.read_text().strip() if baked.is_file() else 'source checkout'


REPO = Product(REPO_ROOT)
INSTALLED = Product(INSTALLED_ROOT)


def under_test() -> Product | None:
    pid = kd_client.running_pid()
    if pid is None:
        return None
    script = next(argument for argument in processes.arguments(pid) if argument.endswith('main.py'))
    return Product(Path(processes.working_dir(pid), script).resolve().parents[1])
