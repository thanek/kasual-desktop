from collections.abc import Callable

from domain.catalog.app import App
from domain.lifecycle.prompts import Prompts

LaunchRefusal = Callable[[App], str | None]


def vod_needs_packaged_firefox(firefox_is_a_snap: Callable[[], bool],
                               prompts: Prompts) -> LaunchRefusal:
    def refusal(app: App) -> str | None:
        if app.is_vod_kiosk and firefox_is_a_snap():
            return prompts.vod_needs_packaged_firefox()
        return None

    return refusal
