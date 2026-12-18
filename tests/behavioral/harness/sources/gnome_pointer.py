import json
import os

from PyQt6.QtDBus import QDBusConnection, QDBusMessage

from infrastructure.linux.input.extension_pointer_hiding import (
    NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES,
)
from tests.behavioral.harness.virtual_mouse import VirtualMouse

_INTROSPECTABLE = 'org.freedesktop.DBus.Introspectable'
_BUS = ('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus')


def _call(service: str, path: str, interface: str, method: str, *args) -> QDBusMessage:
    message = QDBusMessage.createMethodCall(service, path, interface, method)
    message.setArguments(list(args))
    return QDBusConnection.sessionBus().call(message)


def _answer(reply: QDBusMessage):
    if reply.type() != QDBusMessage.MessageType.ReplyMessage:
        raise RuntimeError(reply.errorMessage())
    return reply.arguments()[0]


class GnomePointerSource:
    _HELPER = ('org.consoledesktop.GnomeHelper', '/org/consoledesktop/GnomeHelper',
               'org.consoledesktop.GnomeHelper')

    def __init__(self) -> None:
        self._seen: list[dict] = []

    def is_available(self) -> bool:
        try:
            return 'PointerState' in _answer(
                _call(self._HELPER[0], self._HELPER[1], _INTROSPECTABLE, 'Introspect'))
        except RuntimeError:
            return False

    def state(self) -> str:
        owned = _answer(_call(*_BUS, 'NameHasOwner', NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES))
        x, y = self._pointer_state()['at']
        return (f'KD {"owns" if owned else "does NOT own"} '
                f'{NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES}; the pointer stands at {x},{y}')

    def place(self, mouse: VirtualMouse) -> None:
        state = self._pointer_state()
        stage_width, stage_height = state['stage']
        x, y, width, height = state['kasual_monitor']
        mouse.place((x + width / 2) / stage_width, (y + height / 2) / stage_height)

    def drawn(self) -> bool:
        state = self._pointer_state()
        self._seen.append(state)
        return state['drawn']

    def keep_evidence(self, kept: str) -> None:
        with open(os.path.join(kept, 'pointer-states.json'), 'w', encoding='utf-8') as out:
            json.dump(self._seen[-20:], out, indent=1)

    def discard(self) -> None:
        self._seen.clear()

    def _pointer_state(self) -> dict:
        return json.loads(_answer(_call(*self._HELPER, 'PointerState')))
