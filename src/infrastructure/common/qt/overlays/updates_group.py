"""The part of the System settings that tells whether a newer Kasual Desktop is out."""

from functools import partial

from PyQt6.QtWidgets import QLabel

from domain.shared.feedback import Cue
from domain.shared.i18n import translate
from domain.updates.view import details, status_line, updates_label
from domain.updates.watch import UpdateWatch
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.choice_row import choice_row, choice_row_label
from .settings_groups import Heading, Offered, SettingsHost, SwitchGroup
from .settings_rows import Row, refresh_caption

_DETAILS_PX = 16


def updates_groups(updates: UpdateWatch | None) -> Offered:
    if updates is None:
        return []
    return [(Heading(translate("Kasual Desktop", "New versions")), UpdatesGroup(updates))]


class UpdatesGroup:
    def __init__(self, updates: UpdateWatch) -> None:
        self._updates = updates

    def fill(self, host: SettingsHost, section: object) -> None:
        SwitchGroup(updates_label(), self._updates).fill(host, section)
        frame, layout = choice_row()
        self._status = QLabel()
        self._status.setStyleSheet(choice_row_label())
        layout.addWidget(self._status, 1)
        layout.addWidget(refresh_caption(translate("Kasual Desktop", "Check now")))
        host.add_row(section, Row(frame, activate=partial(self._check, host)))
        self._details = QLabel()
        self._details.setWordWrap(True)
        self._details.setStyleSheet(styles.label(_DETAILS_PX))
        host.add_widget(section, self._details)
        stop_following = self._updates.on_changed(lambda _status: self._show())
        frame.destroyed.connect(lambda: stop_following())
        self._show()

    def _check(self, host: SettingsHost) -> None:
        self._updates.check_now()
        host.feedback.play(Cue.SELECT)

    def _show(self) -> None:
        self._status.setText(status_line(self._updates))
        self._details.setText(details(self._updates))
        self._details.setVisible(bool(self._details.text()))
