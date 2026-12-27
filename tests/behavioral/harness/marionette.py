"""Firefox's own remote protocol, to lend a release build the unsigned extension of this repository."""

from __future__ import annotations

import json
import socket
import time
from pathlib import Path

ENABLED = {'MOZ_MARIONETTE': '1'}
_ADDRESS = ('127.0.0.1', 2828)
_RETRY_S = 0.3
_ANSWER_S = 20.0


class Marionette:
    def __init__(self, connect_within_s: float) -> None:
        self._socket = _connected(connect_within_s)
        self._socket.settimeout(_ANSWER_S)
        self._incoming = self._socket.makefile('rb')
        self._sent = 0
        self._read()
        self._ask('WebDriver:NewSession', {})

    def install_temporarily(self, extension: Path) -> None:
        self._ask('Addon:Install', {'path': str(extension), 'temporary': True})

    def close(self) -> None:
        self._incoming.close()
        self._socket.close()

    def _ask(self, command: str, parameters: dict) -> object:
        self._sent += 1
        body = json.dumps([0, self._sent, command, parameters]).encode()
        self._socket.sendall(f'{len(body)}:'.encode() + body)
        _kind, _id, error, answer = self._read()
        if error:
            raise RuntimeError(f'{command}: {error["message"]}')
        return answer

    def _read(self) -> list:
        length = b''
        while (character := self._incoming.read(1)) != b':':
            if not character:
                raise ConnectionError('Firefox closed the connection')
            length += character
        return json.loads(self._incoming.read(int(length)))


def _connected(within_s: float) -> socket.socket:
    deadline = time.monotonic() + within_s
    while True:
        try:
            return socket.create_connection(_ADDRESS, _RETRY_S)
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(_RETRY_S)
