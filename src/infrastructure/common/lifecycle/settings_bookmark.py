"""Carries the place in the settings across a restart in place, through the environment the new process inherits."""

import os
from collections.abc import MutableMapping

from domain.appearance.settings import SettingsBookmark, SettingsPlace

_SETTINGS_PLACE = "KD_RETURN_TO_SETTINGS"


class EnvironmentSettingsBookmark(SettingsBookmark):
    def __init__(self, environment: MutableMapping[str, str] = os.environ) -> None:
        self._environment = environment

    def keep(self, place: SettingsPlace) -> None:
        self._environment[_SETTINGS_PLACE] = f"{place.section}:{place.row}"

    def take(self) -> SettingsPlace | None:
        section, _, row = self._environment.pop(_SETTINGS_PLACE, "").partition(":")
        if not (section.isdigit() and row.isdigit()):
            return None
        return SettingsPlace(int(section), int(row))
