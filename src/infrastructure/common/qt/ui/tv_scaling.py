"""Restarts Kasual Desktop with Qt scaling each screen so a tile fills the chosen share of its height."""

import logging
import os
from collections.abc import Callable, Iterator, MutableMapping
from fractions import Fraction

from PyQt6.QtGui import QGuiApplication, QScreen

from domain.display.tv_scale import (
    UNSCALED, ScreenSize, scale_on, scales_for, scales_for_foreign_apps, shared_shrink,
)

logger = logging.getLogger(__name__)

_QT_SCREEN_SCALES = "QT_SCREEN_SCALE_FACTORS"
_SCALES_SET_BY_KASUAL_DESKTOP = "KD_SCREEN_SCALE_FACTORS"
_RESTARTED_TO_RESCALE = "KD_RESTARTED_TO_RESCALE"
_QT_SHARED_SCALE = "QT_SCALE_FACTOR"
_QT_HIGHDPI_SWITCH = "QT_ENABLE_HIGHDPI_SCALING"


def scale_to_the_screens(app: QGuiApplication, tile_share: Fraction,
                         restart_in_place: Callable[[], None]) -> None:
    just_rescaled = os.environ.pop(_RESTARTED_TO_RESCALE, None) is not None
    if just_rescaled or scaled_by_the_user():
        return
    applied = _applied_scales()
    wanted = _wanted_scales(app, applied, tile_share)
    if wanted == applied:
        return
    logger.info("Scaling screens so a tile fills %s of their height", tile_share)
    logger.info("Screen scales asked of Qt: %s", _written(wanted) or "none")
    _ask_qt_for(wanted, os.environ)
    os.environ[_RESTARTED_TO_RESCALE] = "1"
    restart_in_place()


def keep_the_interface_size_from(foreign_app_env: MutableMapping[str, str], app: QGuiApplication) -> None:
    if not scaled_by_the_user():
        sizes = _sizes_without_our_scale(app, _applied_scales())
        _ask_qt_for(scales_for_foreign_apps(sizes), foreign_app_env)


def drop_our_scale(foreign_app_env: MutableMapping[str, str]) -> None:
    if not scaled_by_the_user():
        _ask_qt_for({}, foreign_app_env)
        del foreign_app_env[_SCALES_SET_BY_KASUAL_DESKTOP]


def kasual_desktop_scale_is_stale(app: QGuiApplication, tile_share: Fraction) -> bool:
    if scaled_by_the_user():
        return False
    applied = _applied_scales()
    return _wanted_scales(app, applied, tile_share) != applied


def kasual_desktop_scale_on(screen: QScreen | None) -> float:
    if screen is None or scaled_by_the_user():
        return UNSCALED
    return scale_on(screen.name(), _applied_scales())


def _applied_scales() -> dict[str, float]:
    return _parsed(os.environ.get(_SCALES_SET_BY_KASUAL_DESKTOP, ""))


def _wanted_scales(app: QGuiApplication, applied: dict[str, float],
                   tile_share: Fraction) -> dict[str, float]:
    return scales_for(_sizes_without_our_scale(app, applied), applied, tile_share)


def scaled_by_the_user() -> bool:
    ours = _qt_scaling_for(_applied_scales())
    foreign_scales = any(os.environ.get(name) != value for name, value in ours.items())
    return foreign_scales or _QT_HIGHDPI_SWITCH in os.environ


def _sizes_without_our_scale(app: QGuiApplication, applied: dict[str, float]) -> Iterator[ScreenSize]:
    return (_size_without_our_scale(screen, applied) for screen in app.screens())


def _size_without_our_scale(screen: QScreen, applied: dict[str, float]) -> ScreenSize:
    scale = scale_on(screen.name(), applied)
    size = screen.geometry().size()
    return ScreenSize(screen.name(), round(size.width() * scale), round(size.height() * scale))


def _ask_qt_for(scales: dict[str, float], env: MutableMapping[str, str]) -> None:
    for name, setting in _qt_scaling_for(scales).items():
        if setting is None:
            env.pop(name, None)
        else:
            env[name] = setting
    env[_SCALES_SET_BY_KASUAL_DESKTOP] = _written(scales)


def _qt_scaling_for(scales: dict[str, float]) -> dict[str, str | None]:
    """Qt raises per-screen factors below 1 to 1, so shrinking goes through the one shared by all screens."""
    shrink = shared_shrink(scales)
    return {
        _QT_SHARED_SCALE: f"{shrink:g}" if shrink < UNSCALED else None,
        _QT_SCREEN_SCALES: _written({name: scale / shrink for name, scale in scales.items()}) or None,
    }


def _written(scales: dict[str, float]) -> str:
    return ";".join(f"{name}={scale:g}" for name, scale in scales.items())


def _parsed(value: str) -> dict[str, float]:
    scales = {}
    for entry in filter(None, value.split(";")):
        name, _, scale = entry.rpartition("=")
        try:
            scales[name] = float(scale)
        except ValueError:
            continue
    return scales
