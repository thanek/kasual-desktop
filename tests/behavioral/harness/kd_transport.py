"""How the harness reaches a test API: the session bus, or a named pipe on Windows."""

import json
import sys
from typing import Protocol

from tests.behavioral.harness import timeouts


class KasualDesktopUnavailable(RuntimeError):
    pass


class Transport(Protocol):
    def ask(self, method: str, *arguments: object) -> str: ...


class SessionBus:
    def __init__(self, service: str, path: str) -> None:
        from PyQt6.QtDBus import QDBusConnection, QDBusInterface
        self._service = service
        self._iface = QDBusInterface(service, path, '', QDBusConnection.sessionBus())

    def ask(self, method: str, *arguments: object) -> str:
        from PyQt6.QtDBus import QDBusMessage
        reply = self._iface.call(method, *arguments)
        if reply.type() != QDBusMessage.MessageType.ReplyMessage:
            raise KasualDesktopUnavailable(
                f'no answer from {self._service}: {reply.errorMessage()}')
        return reply.arguments()[0]


class NamedPipe:
    def __init__(self, name: str) -> None:
        self._name = name

    def ask(self, method: str, *arguments: object) -> str:
        from PyQt6.QtNetwork import QLocalSocket
        patience_ms = int(timeouts.TEST_API * 1000)
        pipe = QLocalSocket()
        pipe.connectToServer(self._name)
        if not pipe.waitForConnected(patience_ms):
            raise KasualDesktopUnavailable(f'no pipe {self._name}: {pipe.errorString()}')
        pipe.write(json.dumps({'method': method, 'arguments': arguments}).encode() + b'\n')
        while not pipe.canReadLine():
            if not pipe.waitForReadyRead(patience_ms):
                raise KasualDesktopUnavailable(
                    f'no answer on {self._name}: {pipe.errorString()}')
        reply = json.loads(bytes(pipe.readLine()))
        if 'error' in reply:
            raise KasualDesktopUnavailable(f'{method} refused: {reply["error"]}')
        return reply['answer']


def build_transport(service: str, path: str, pipe: str) -> Transport:
    return NamedPipe(pipe) if sys.platform == 'win32' else SessionBus(service, path)
