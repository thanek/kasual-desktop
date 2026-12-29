"""How the search for a newer release reads on screen."""

from datetime import datetime

from domain.notifications.notification import Notification
from domain.shared.i18n import translate
from domain.updates.project_page import RELEASES_ADDRESS
from domain.updates.watch import UpdateStatus, UpdateWatch


def updates_label() -> str:
    return translate("Kasual Desktop", "Notify about new versions")


def status_line(updates: UpdateWatch) -> str:
    status = updates.status
    if status is UpdateStatus.CHECKING:
        return translate("Kasual Desktop", "Checking for a new version…")
    if status is UpdateStatus.FAILED:
        return translate("Kasual Desktop", "Could not check for a new version")
    if status is UpdateStatus.AVAILABLE:
        return _is_available(updates.available)
    if status is UpdateStatus.LATEST:
        return translate("Kasual Desktop", "You have the latest version: {0}").format(updates.installed)
    return _installed_version(updates)


def details(updates: UpdateWatch) -> str:
    if updates.status is not UpdateStatus.AVAILABLE:
        return ""
    return f"{_installed_version(updates)}\n{_where_to_download()}"


def new_version_notification(version: str, at: datetime) -> Notification:
    return Notification(app_name="Kasual Desktop", summary=_is_available(version), body=_where_to_download(),
                        timestamp=at, icon="kasual-desktop")


def _is_available(version: str) -> str:
    return translate("Kasual Desktop", "Version {0} is available").format(version)


def _installed_version(updates: UpdateWatch) -> str:
    return translate("Kasual Desktop", "Installed version: {0}").format(updates.installed)


def _where_to_download() -> str:
    return translate("Kasual Desktop", "Download it from {0}").format(RELEASES_ADDRESS)
