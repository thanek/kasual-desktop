"""Whether the system starts Kasual Desktop on its own."""

from typing import Protocol

from domain.shared.i18n import translate
from domain.shared.switch import Switch


class Autostart(Switch, Protocol): ...


def autostart_label() -> str:
    return translate("Kasual Desktop", "Start Kasual Desktop at system startup")
