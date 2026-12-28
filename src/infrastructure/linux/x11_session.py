"""An X11 session, where Kasual Desktop can only say that it needs Wayland."""

import os
from collections.abc import MutableMapping

from infrastructure.linux.wayland.client import wayland_answers

_PLATFORM = "QT_QPA_PLATFORM"


def in_an_x11_session() -> bool:
    return (bool(os.environ.get("DISPLAY"))
            and os.environ.get(_PLATFORM) != "offscreen"
            and not wayland_answers())


def let_qt_draw_on_x11(environ: MutableMapping[str, str]) -> None:
    environ[_PLATFORM] = "xcb"
