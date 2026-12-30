"""Asking the user a question, and what to do once they agree."""

from collections.abc import Callable

AskToConfirm = Callable[[str, Callable[[], None]], None]
