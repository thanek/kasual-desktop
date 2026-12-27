"""Keeps the OS screensaver out of the way of a gamepad session.

Compositors never see pad input (libinput ignores joysticks and we grab the
device exclusively), so the session keeps idling during play. Two mechanisms:

- ``ScreenSaverInhibitor`` — prevention: holds a freedesktop ScreenSaver
  inhibition while KD is on screen (KDE, GNOME and hypridle all honour it).
- The shared ``ScreenSaverWaker`` — cure: pokes user activity on pad input, waking
  an already-active screensaver. The wake call is compositor-specific and injected
  as ``send`` — see ``CompositorBackend.screensaver_waker``.
"""

import logging

from PyQt6.QtCore import QMetaType
from PyQt6.QtDBus import QDBusArgument, QDBusConnection, QDBusMessage

logger = logging.getLogger(__name__)

_SCREENSAVER_SVC  = "org.freedesktop.ScreenSaver"
_SCREENSAVER_PATH = "/org/freedesktop/ScreenSaver"

def freedesktop_activity_message() -> QDBusMessage:
    return QDBusMessage.createMethodCall(
        _SCREENSAVER_SVC, _SCREENSAVER_PATH,
        _SCREENSAVER_SVC, "SimulateUserActivity",
    )


def simulate_freedesktop_activity() -> None:
    """KDE: resets the compositor idle timers and dismisses a passwordless locker.
    Fire-and-forget, so a desktop without the service costs a no-op message."""
    QDBusConnection.sessionBus().asyncCall(freedesktop_activity_message())


def inhibit_message() -> QDBusMessage:
    msg = QDBusMessage.createMethodCall(
        _SCREENSAVER_SVC, _SCREENSAVER_PATH, _SCREENSAVER_SVC, "Inhibit")
    msg.setArguments(["Kasual Desktop", "Gamepad UI is on screen"])
    return msg


def uninhibit_message(cookie: int) -> QDBusMessage:
    arg = QDBusArgument()
    arg.add(cookie, QMetaType.Type.UInt.value)
    msg = QDBusMessage.createMethodCall(
        _SCREENSAVER_SVC, _SCREENSAVER_PATH, _SCREENSAVER_SVC, "UnInhibit")
    msg.setArguments([arg])
    return msg


class ScreenSaverInhibitor:
    """Holds one freedesktop ScreenSaver inhibition; idempotent both ways."""

    def __init__(self) -> None:
        self._cookie: int | None = None

    def inhibit(self) -> None:
        if self._cookie is not None:
            return
        reply = QDBusConnection.sessionBus().call(inhibit_message())
        if reply.type() == QDBusMessage.MessageType.ReplyMessage and reply.arguments():
            self._cookie = int(reply.arguments()[0])
        else:
            logger.debug("ScreenSaver Inhibit unavailable: %s", reply.errorMessage())

    def release(self) -> None:
        if self._cookie is None:
            return
        QDBusConnection.sessionBus().asyncCall(uninhibit_message(self._cookie))
        self._cookie = None
