"""Asking the user to confirm a system action."""

from collections.abc import Callable

from domain.system.actions import ACTIONS
from domain.shared.i18n import translate


def make_action_confirm(
    show_confirm: Callable[[str, Callable[[], None]], None],
) -> Callable[[str, Callable[[], None]], None]:
    """Adapt a (question_text, on_confirmed) opener into the (action_key,
    on_confirmed) callback the ActionRunner expects, resolving the localized
    question for the key."""
    def confirm(action_key: str, on_confirmed: Callable[[], None]) -> None:
        question = translate("Kasual Desktop", ACTIONS[action_key].confirm_question)
        show_confirm(question, on_confirmed)
    return confirm
