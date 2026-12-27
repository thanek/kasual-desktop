"""How the harness reaches Kasual Desktop's test API: the session bus, or a named pipe on Windows."""

import json
import sys
from typing import Protocol

from tests.behavioral.harness import timeouts


class KasualDesktopUnavailable(RuntimeError):
    pass


class Transport(Protocol):
    def ask(self, method: str, *arguments: object) -> str: ...


class SessionBus:
    _SERVICE = 'org.consoledesktop.KasualDesktop'
    _PATH = '/Shell'

    def __init__(self) -> None:
        from PyQt6.QtDBus import QDBusConnection, QDBusInterface
        self._iface = QDBusInterface(
            self._SERVICE, self._PATH, '', QDBusConnection.sessionBus(),
        )

    def ask(self, method: str, *arguments: object) -> str:
        from PyQt6.QtDBus import QDBusMessage
        reply = self._iface.call(method, *arguments)
        if reply.type() != QDBusMessage.MessageType.ReplyMessage:
            raise KasualDesktopUnavailable(
                f'no answer from {self._SERVICE}: {reply.errorMessage()}')
        return reply.arguments()[0]


class NamedPipe:
    def __init__(self, name: str | None = None) -> None:
        from infrastructure.windows.introspection import PIPE_NAME
        self._name = name or PIPE_NAME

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


def build_transport() -> Transport:
    return NamedPipe() if sys.platform == 'win32' else SessionBus()
