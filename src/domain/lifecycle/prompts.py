"""The user-facing message-template port (localized) and its default impl."""

from typing import Protocol

from domain.shared.text import truncate
from domain.shared.i18n import translate


class Prompts(Protocol):
    """User-facing message templates (localized)."""

    def close_confirm(self, name: str) -> str: ...
    def unpin_confirm(self, name: str) -> str: ...
    def launch_failed(self, error: str) -> str: ...
    def web_kiosk_needs_a_firefox_for_the_pad(self) -> str: ...
    def needs_a_wayland_session(self) -> str: ...


class LocalizedPrompts(Prompts):
    """The "Desktop" translation context is kept stable so existing locale entries
    keep resolving."""

    def close_confirm(self, name: str) -> str:
        return translate(
            "Desktop", 'Are you sure you want to close\n"{0}"?'
        ).format(truncate(name, 40))

    def unpin_confirm(self, name: str) -> str:
        return translate(
            "Desktop", 'Are you sure you want to unpin\n"{0}"?'
        ).format(truncate(name, 40))

    def launch_failed(self, error: str) -> str:
        return translate(
            "Desktop", "Failed to launch application:\n{0}"
        ).format(error)

    def web_kiosk_needs_a_firefox_for_the_pad(self) -> str:
        return translate(
            "Desktop",
            "Web apps need a Firefox that is not a snap.\n"
            "A snap does not load the Kasual Desktop extension.",
        )

    def needs_a_wayland_session(self) -> str:
        return translate(
            "Desktop",
            "Kasual Desktop works only on Wayland, and this is an X11 session.\n\n"
            "Log out and choose a Wayland session on the login screen, "
            "for example \"Cinnamon (Wayland)\".",
        )
