"""Keeps the scale set in Windows out of Kasual Desktop, which sizes itself to the screen, and Kasual Desktop's out of the apps it launches."""

import os
from collections.abc import Iterator, MutableMapping
from contextlib import contextmanager

from infrastructure.common.qt.ui.tv_scaling import drop_our_scale

_QT_DPI = "QT_FONT_DPI"
_DPI_SET_BY_KASUAL_DESKTOP = "KD_FONT_DPI"
_UNSCALED_DPI = "96"


def set_the_scale_of_windows_aside(environment: MutableMapping[str, str] = os.environ) -> None:
    if _QT_DPI not in environment:
        environment[_QT_DPI] = environment[_DPI_SET_BY_KASUAL_DESKTOP] = _UNSCALED_DPI


@contextmanager
def scale_left_to_windows() -> Iterator[None]:
    before = dict(os.environ)
    leave_the_scale_to_windows(os.environ)
    try:
        yield
    finally:
        os.environ.update(before)


def leave_the_scale_to_windows(foreign_app_env: MutableMapping[str, str]) -> None:
    drop_our_scale(foreign_app_env)
    ours = foreign_app_env.pop(_DPI_SET_BY_KASUAL_DESKTOP, None)
    if ours is not None and foreign_app_env.get(_QT_DPI) == ours:
        del foreign_app_env[_QT_DPI]
