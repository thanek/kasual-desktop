"""Keeps the silent Steam Input gamepad away from games Kasual Desktop starts outside Steam."""

from collections.abc import Mapping

from domain.catalog.app import App

_PROTON_READS_KASUAL_PAD_NOT_STEAM_INPUT = {"PROTON_NO_STEAMINPUT": "1"}


def steam_input_launch_env(app: App) -> Mapping[str, str]:
    if not app.is_game or app.launches_through_steam:
        return {}
    return _PROTON_READS_KASUAL_PAD_NOT_STEAM_INPUT
