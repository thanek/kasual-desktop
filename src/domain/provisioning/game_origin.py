"""Which library a tile comes from."""

from domain.catalog.app import App
from domain.provisioning.recommended_apps import RECOMMENDED, is_recommended


def library_of(app: App) -> str | None:
    if app.store is not None:
        return app.store.name
    return RECOMMENDED if is_recommended(app) else None
