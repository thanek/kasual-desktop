"""Session-bus caller for a desktop shell's Kasual Helper extension."""

from __future__ import annotations

import logging

from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

logger = logging.getLogger(__name__)


def succeeded(reply: QDBusMessage) -> bool:
    return reply.type() == QDBusMessage.MessageType.ReplyMessage


class ShellExtensionBus:
    def __init__(self, service: str, object_path: str, interface: str) -> None:
        self.service = service
        self.object_path = object_path
        self.interface = interface
        self._iface: QDBusInterface | None = None
        self._focus_requests = 0

    def call(self, method: str, *args) -> QDBusMessage:
        if self._iface is None:
            self._iface = QDBusInterface(
                self.service, self.object_path, self.interface,
                QDBusConnection.sessionBus())
        return self._iface.call(method, *args)

    def call_ignoring_reply(self, method: str, *args) -> None:
        message = QDBusMessage.createMethodCall(
            self.service, self.object_path, self.interface, method)
        message.setArguments(list(args))
        QDBusConnection.sessionBus().asyncCall(message)

    def answers(self) -> bool:
        return succeeded(self.call("Ping"))

    def list_windows_json(self) -> str | None:
        reply = self.call("ListWindows")
        if not succeeded(reply):
            logger.debug("ListWindows failed: %s", reply.errorMessage())
            return None
        arguments = reply.arguments()
        return arguments[0] if arguments else "[]"

    def activate_window(self, window_id: str) -> None:
        self.request_focus("ActivateWindow", window_id)

    def request_focus(self, method: str, target: str) -> None:
        self._focus_requests += 1
        self.call(method, target)

    def focus_requests_so_far(self) -> int:
        return self._focus_requests
