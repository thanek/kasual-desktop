"""Restarts Kasual Desktop with Qt scaling each screen so a tile fills a third of its height."""

import logging
import os
from collections.abc import Callable

from PyQt6.QtGui import QGuiApplication, QScreen

from domain.display.tv_scale import UNSCALED, ScreenSize, scales_for

logger = logging.getLogger(__name__)

_QT_SCREEN_SCALES = "QT_SCREEN_SCALE_FACTORS"
_SCALES_SET_BY_KASUAL_DESKTOP = "KD_SCREEN_SCALE_FACTORS"
_RESTARTED_TO_RESCALE = "KD_RESTARTED_TO_RESCALE"
_USER_WIDE_QT_SCALING = ("QT_SCALE_FACTOR", "QT_ENABLE_HIGHDPI_SCALING")


def scale_like_a_full_hd_tv(app: QGuiApplication, restart_in_place: Callable[[], None]) -> None:
    just_rescaled = os.environ.pop(_RESTARTED_TO_RESCALE, None) is not None
    if just_rescaled or _scaled_by_the_user():
        return
    applied = _applied_scales()
    wanted = _wanted_scales(app, applied)
    if wanted == applied:
        return
    _ask_qt_for(wanted)
    restart_in_place()


def kasual_desktop_scale_is_stale(app: QGuiApplication) -> bool:
    if _scaled_by_the_user():
        return False
    applied = _applied_scales()
    return _wanted_scales(app, applied) != applied


def kasual_desktop_scale_on(screen: QScreen | None) -> float:
    if screen is None or _scaled_by_the_user():
        return UNSCALED
    return _applied_scales().get(screen.name(), UNSCALED)


def _applied_scales() -> dict[str, float]:
    return _parsed(os.environ.get(_QT_SCREEN_SCALES, ""))


def _wanted_scales(app: QGuiApplication, applied: dict[str, float]) -> dict[str, float]:
    return scales_for((_size_without_our_scale(screen, applied) for screen in app.screens()), applied)


def _scaled_by_the_user() -> bool:
    screen_scales = os.environ.get(_QT_SCREEN_SCALES)
    ours = os.environ.get(_SCALES_SET_BY_KASUAL_DESKTOP)
    foreign_screen_scales = screen_scales is not None and screen_scales != ours
    return foreign_screen_scales or any(name in os.environ for name in _USER_WIDE_QT_SCALING)


def _size_without_our_scale(screen: QScreen, applied: dict[str, float]) -> ScreenSize:
    scale = applied.get(screen.name(), UNSCALED)
    size = screen.geometry().size()
    return ScreenSize(screen.name(), round(size.width() * scale), round(size.height() * scale))


def _ask_qt_for(scales: dict[str, float]) -> None:
    value = ";".join(f"{name}={scale:g}" for name, scale in scales.items())
    logger.info("Scaling screens so a tile fills a third of their height: %s", value or "none")
    if value:
        os.environ[_QT_SCREEN_SCALES] = value
    else:
        os.environ.pop(_QT_SCREEN_SCALES, None)
    os.environ[_SCALES_SET_BY_KASUAL_DESKTOP] = value
    os.environ[_RESTARTED_TO_RESCALE] = "1"


def _parsed(value: str) -> dict[str, float]:
    scales = {}
    for entry in filter(None, value.split(";")):
        name, _, scale = entry.rpartition("=")
        try:
            scales[name] = float(scale)
        except ValueError:
            continue
    return scales
