import sys
from unittest.mock import MagicMock

import pytest
from PyQt6.QtCore import QThread

from tests.behavioral.harness.kd_transport import KasualDesktopUnavailable, NamedPipe

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="named pipes")


class Asking(QThread):
    def __init__(self, name, method, *arguments):
        super().__init__()
        self._question = (name, method, arguments)
        self.answer = None
        self.refusal = None

    def run(self):
        name, method, arguments = self._question
        try:
            self.answer = NamedPipe(name).ask(method, *arguments)
        except KasualDesktopUnavailable as error:
            self.refusal = str(error)


@pytest.fixture
def api():
    api = MagicMock()
    api.snapshot.return_value = '{"tiles": []}'
    api.flood_surfaces.side_effect = lambda flooded: f'{{"flooded": "{flooded}"}}'
    return api


@pytest.fixture
def ask(qtbot, api):
    from infrastructure.windows.introspection import ShellIntrospectionPipe
    pipe = ShellIntrospectionPipe(api, name="kasual-desktop-unit-test")

    def asked(method, *arguments):
        asking = Asking("kasual-desktop-unit-test", method, *arguments)
        asking.start()
        qtbot.waitUntil(asking.isFinished, timeout=3000)
        return asking
    yield asked
    pipe._server.close()


def test_the_snapshot_is_handed_over_as_the_shell_gave_it(ask):
    assert ask("Snapshot").answer == '{"tiles": []}'


def test_arguments_reach_the_shell(ask):
    assert ask("FloodSurfaces", True).answer == '{"flooded": "True"}'


def test_one_question_after_another_is_answered(ask):
    assert [ask("Snapshot").answer for _ in range(3)] == ['{"tiles": []}'] * 3


def test_an_unknown_method_is_refused_and_the_shell_lives_on(ask):
    assert "Reboot" in ask("Reboot").refusal
    assert ask("Snapshot").answer == '{"tiles": []}'


def test_nobody_listening_is_reported():
    with pytest.raises(KasualDesktopUnavailable):
        NamedPipe("kasual-desktop-nobody-here").ask("Snapshot")
