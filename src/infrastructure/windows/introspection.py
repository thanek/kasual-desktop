"""Publishes the shell snapshot on a named pipe for a test harness, one JSON line asked and one answered per connection."""

import json
import logging
from collections.abc import Callable

from PyQt6.QtCore import QObject
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from infrastructure.common.qt.shell_test_api import ShellTestApi

logger = logging.getLogger(__name__)

PIPE_NAME = 'kasual-desktop-test-api'


class ShellIntrospectionPipe(QObject):
    def __init__(self, api: ShellTestApi, parent: QObject | None = None,
                 name: str = PIPE_NAME) -> None:
        super().__init__(parent)
        self._methods: dict[str, Callable[..., str]] = {
            'Snapshot': api.snapshot,
            'FloodSurfaces': api.flood_surfaces,
        }
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._take_connections)
        if self._server.listen(name):
            logger.info('Test API published (%s)', self._server.fullServerName())
        else:
            logger.warning('Test API unavailable: %s', self._server.errorString())

    def _take_connections(self) -> None:
        while (client := self._server.nextPendingConnection()) is not None:
            client.readyRead.connect(lambda c=client: self._answer(c))
            client.disconnected.connect(client.deleteLater)

    def _answer(self, client: QLocalSocket) -> None:
        if not client.canReadLine():
            return
        client.write(self._reply_to(bytes(client.readLine())) + b'\n')
        client.disconnectFromServer()

    def _reply_to(self, line: bytes) -> bytes:
        try:
            request = json.loads(line)
            method = self._methods[request['method']]
            arguments = request['arguments']
        except (ValueError, KeyError, TypeError) as error:
            logger.warning('Test API refused a request: %r', error)
            return json.dumps({'error': repr(error)}).encode()
        return json.dumps({'answer': method(*arguments)}).encode()
