"""Copies of Python under names of their own: Windows knows a window's app by its executable's name."""

from __future__ import annotations

import os
import shutil
import sys
import sysconfig
from pathlib import Path


class NamedInterpreters:
    def __init__(self, directory: Path) -> None:
        self._scripts = directory / 'Scripts'
        self._base = Path(sys._base_executable).parent
        self._scripts.mkdir(parents=True, exist_ok=True)
        (directory / 'pyvenv.cfg').write_text(f'home = {self._base}\n', encoding='utf-8')
        for library in self._base.glob('*.dll'):
            shutil.copy2(library, self._scripts)

    @property
    def environment(self) -> dict[str, str]:
        return {'PYTHONPATH': os.pathsep.join(
            dict.fromkeys((sysconfig.get_path('purelib'), sysconfig.get_path('platlib'))))}

    def named(self, name: str) -> str:
        return str(shutil.copy2(self._base / 'python.exe', self._scripts / f'{name}.exe'))
