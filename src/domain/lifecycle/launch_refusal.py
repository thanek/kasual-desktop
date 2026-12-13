from collections.abc import Callable

from domain.catalog.app import App
from domain.lifecycle.prompts import Prompts

LaunchRefusal = Callable[[App], str | None]


def web_kiosk_needs_packaged_firefox(firefox_is_a_snap: Callable[[], bool],
                               prompts: Prompts) -> LaunchRefusal:
    def refusal(app: App) -> str | None:
        if app.is_web_kiosk and firefox_is_a_snap():
            return prompts.web_kiosk_needs_packaged_firefox()
        return None

    return refusal
