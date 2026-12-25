"""Tests for LayerShellQt as a setup requirement."""

import pytest

from domain.preflight.layer_shell import LayerShellSurfaces
from domain.preflight.layer_shell_recipes import PACKAGE, all_recipes
from domain.setup.gate import SetupGate
from domain.setup.plan import MachineProfile, Readiness
from domain.setup.readiness import SetupReadiness


class _Facts:
    def __init__(self, distro: str, like: tuple[str, ...]) -> None:
        self._machine = MachineProfile(arch="x86_64", distro_id=distro, like=like)

    def machine(self) -> MachineProfile:
        return self._machine

    def has_command(self, name: str) -> bool:
        return False

    def path_exists(self, pattern: str) -> bool:
        return False


class _View:
    def __init__(self) -> None:
        self.reports = []

    def present(self, report, on_recheck, on_done, on_abort, on_remedy, probe=None,
                leave_once_met=False):
        self.reports.append(report)
        self.on_done = on_done
        self.on_abort = on_abort


def _readiness(*, available, distro="fedora", like=()):
    return SetupReadiness(
        LayerShellSurfaces(lambda: available), _Facts(distro, like), all_recipes())


class TestReadiness:
    def test_a_working_layer_shell_needs_no_card(self):
        assert _readiness(available=True).report().state is Readiness.READY

    def test_a_missing_one_is_reported(self):
        report = _readiness(available=False).report()
        assert report.state is Readiness.INCOMPLETE
        assert not report.statuses[0].met

    @pytest.mark.parametrize("distro, like, command", [
        ("debian", (), f"sudo apt install {PACKAGE}"),
        ("linuxmint", ("ubuntu", "debian"), f"sudo apt install {PACKAGE}"),
        ("fedora", (), f"sudo dnf install {PACKAGE}"),
        ("arch", (), f"sudo pacman -S {PACKAGE}"),
    ])
    def test_each_family_gets_its_own_command(self, distro, like, command):
        report = _readiness(available=False, distro=distro, like=like).report()
        assert report.steps[0].step.command == command

    def test_an_unknown_distro_is_told_what_to_install_not_how(self):
        step = _readiness(available=False, distro="void").report().steps[0].step
        assert step.command == ""
        assert PACKAGE in step.instruction

    @pytest.mark.parametrize("distro", ["debian", "fedora", "arch", "void"])
    def test_every_recipe_ends_by_restarting(self, distro):
        report = _readiness(available=False, distro=distro).report()
        assert "Restart" in report.steps[-1].step.title
        assert all(not status.done for status in report.steps)


class TestGate:
    @staticmethod
    def _open(*, available):
        view, started = _View(), []
        SetupGate(_readiness(available=available), view).ensure(lambda: started.append(True))
        return view, started

    def test_a_ready_system_never_sees_the_card(self):
        view, started = self._open(available=True)
        assert view.reports == [] and started == [True]

    def test_the_card_lets_the_session_start_anyway(self):
        view, started = self._open(available=False)
        assert view.reports and started == []
        view.on_abort()
        assert started == [True]
