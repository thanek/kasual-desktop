"""Tells the programs of Kasual Desktop, started by the Python it runs on, from everybody else's."""

import sys
from pathlib import PureWindowsPath


def runs_on_our_interpreter(command: str) -> bool:
    return PureWindowsPath(command).parent == PureWindowsPath(sys.executable).parent
