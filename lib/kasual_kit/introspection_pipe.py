"""Answers a test harness on a named pipe, one JSON line asked and one answered per connection."""

import json
import logging
from collections.abc import Callable, Mapping

from PyQt6.QtCore import QObject
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)


class IntrospectionPipe(QObject):
    def __init__(self, name: str, methods: Mapping[str, Callable[..., str]],
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._methods = methods
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._take_connections)
        if self._server.listen(name):
            logger.info('Test API published (%s)', self._server.fullServerName())
        else:
            logger.warning('Test API unavailable: %s', self._server.errorString())

    def close(self) -> None:
        self._server.close()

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
