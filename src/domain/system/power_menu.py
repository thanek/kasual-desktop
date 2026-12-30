"""The Power split-button logic — run a power action and remember the last
*confirmed* choice as the default, so a cancelled confirm never re-points it."""

from __future__ import annotations

from domain.system.actions import POWER_ACTIONS
from domain.system.power_preference import PowerPreference
from domain.system.runner import ActionRunner


class PowerMenu:
    def __init__(self, runner: ActionRunner, prefs: PowerPreference) -> None:
        self._runner = runner
        self._prefs = prefs

    def default_key(self) -> str:
        return self._prefs.default()

    def activate_default(self) -> None:
        self.select(self._prefs.default())

    def select(self, action_key: str) -> None:
        if action_key not in POWER_ACTIONS:
            raise ValueError(f"not a power action: {action_key!r}")
        self._runner.run(action_key, just_before=lambda: self._prefs.set_default(action_key))
