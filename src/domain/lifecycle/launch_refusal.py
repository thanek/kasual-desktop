from collections.abc import Callable

from domain.catalog.app import App
from domain.lifecycle.prompts import Prompts

LaunchRefusal = Callable[[App], str | None]


def web_kiosk_needs_a_firefox_for_the_pad(firefox_cannot_load_it: Callable[[], bool],
                                          prompts: Prompts) -> LaunchRefusal:
    def refusal(app: App) -> str | None:
        if app.is_web_kiosk and firefox_cannot_load_it():
            return prompts.web_kiosk_needs_a_firefox_for_the_pad()
        return None

    return refusal
