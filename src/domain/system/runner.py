"""Executing a system action, once the user agreed to the ones worth asking about."""

from __future__ import annotations

from collections.abc import Callable

from domain.shared.confirmation import AskToConfirm
from domain.shared.i18n import translate
from domain.system.actions import ACTIONS, ActionDeps


class ActionRunner:
    def __init__(self, deps: ActionDeps, ask: AskToConfirm) -> None:
        self._deps = deps
        self._ask = ask

    def run(self, action_key: str, just_before: Callable[[], None] = lambda: None) -> None:
        action = ACTIONS[action_key]

        def execute() -> None:
            just_before()
            action.effect(self._deps)

        if action.confirm_question is None:
            execute()
        else:
            self._ask(translate("Kasual Desktop", action.confirm_question), execute)
