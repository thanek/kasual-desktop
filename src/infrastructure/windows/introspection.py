"""Publishes the shell snapshot on a named pipe for a test harness."""

from PyQt6.QtCore import QObject

from infrastructure.common.qt.shell_test_api import ShellTestApi
from kasual_kit.introspection_pipe import IntrospectionPipe

PIPE_NAME = 'kasual-desktop-test-api'


class ShellIntrospectionPipe(IntrospectionPipe):
    def __init__(self, api: ShellTestApi, parent: QObject | None = None,
                 name: str = PIPE_NAME) -> None:
        super().__init__(name, {
            'Snapshot': api.snapshot,
            'FloodSurfaces': api.flood_surfaces,
        }, parent)
