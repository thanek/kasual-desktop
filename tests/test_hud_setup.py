"""Tests for what the MangoHud settings tab reports: whether MangoHud is set up, and whether the session's environment carries it to every game."""

from domain.setup.plan import MachineProfile, Readiness
from domain.system.hud_setup import NO_HUD_CONFIG, NO_SESSION_HUD, HudInSession
from domain.system.hud_setup_recipes import (
    CONFIG_FILE, MANGOHUD_CONFIG, RELOAD_SESSION, all_recipes,
)
from domain.setup.readiness import SetupReadiness
from infrastructure.linux.hud.mangohud import MangoHudSession


class _Facts:
    def __init__(self, commands=(), paths=()):
        self._commands = commands
        self._paths = paths

    def machine(self) -> MachineProfile:
        return MachineProfile(arch="x86_64", distro_id="fedora")

    def has_command(self, name: str) -> bool:
        return name in self._commands

    def path_exists(self, pattern: str) -> bool:
        return pattern in self._paths


class _Hud:
    def __init__(self, available=True):
        self.available = available

    def is_available(self) -> bool:
        return self.available


def _session(*blocks):
    remaining = iter(blocks)
    return MangoHudSession(lambda: next(remaining))


def _report(environ, hud=None, facts=None):
    return SetupReadiness(
        HudInSession(MangoHudSession(lambda: environ), hud or _Hud()),
        facts or _Facts(),
        all_recipes(),
    ).report()


class TestSessionEnvironment:
    def test_carried_when_the_variable_is_set(self):
        assert _session({"MANGOHUD": "1"}).carried_by_session() is True

    def test_not_carried_without_it(self):
        assert _session({"PATH": "/usr/bin"}).carried_by_session() is False

    def test_not_carried_when_switched_off(self):
        assert _session({"MANGOHUD": "0"}).carried_by_session() is False

    def test_the_kill_switch_wins(self):
        assert _session(
            {"MANGOHUD": "1", "DISABLE_MANGOHUD": "1"}).carried_by_session() is False

    def test_a_session_that_changes_is_seen_without_restarting(self):
        session = _session({}, {"MANGOHUD": "1"})
        assert session.carried_by_session() is False
        assert session.carried_by_session() is True


class TestReadiness:
    def test_a_session_carrying_the_hud_needs_no_card(self):
        assert _report({"MANGOHUD": "1"}).state is Readiness.READY

    def test_a_session_without_it_is_incomplete(self):
        report = _report({})
        assert report.state is Readiness.INCOMPLETE
        assert not report.statuses[0].met

    def test_the_fix_that_reaches_no_other_application_comes_first(self):
        first = _report({}).steps[0].step
        assert first.command == ""
        assert "launcher" in first.title.lower()

    def test_the_session_wide_fix_is_offered_second_with_its_cost(self):
        step = _report({}).steps[-1].step
        assert CONFIG_FILE in step.command
        assert "MANGOHUD=1" in step.command
        assert "every other Vulkan application" in step.instruction

    def test_writing_the_file_is_not_enough_so_the_command_reloads_the_session(self):
        assert RELOAD_SESSION in _report({}).steps[-1].step.command

    def test_the_way_back_is_part_of_the_step(self):
        assert "undo" in _report({}).steps[-1].step.instruction

    def test_the_file_on_disk_leaves_the_step_undone_until_the_session_carries_it(self):
        assert _report({}).steps[-1].done is False

    def test_the_trait_selects_the_recipe(self):
        assert NO_SESSION_HUD in [t for r in all_recipes() for t in r.traits]


class TestWithoutMangoHud:
    def test_the_session_is_not_asked_before_mangohud_is_set_up(self):
        report = _report({"MANGOHUD": "1"}, _Hud(available=False))
        assert report.state is Readiness.INCOMPLETE
        assert "does not see MangoHud" in report.statuses[0].text

    def test_installing_comes_before_the_configuration_file(self):
        steps = _report({}, _Hud(available=False)).steps
        assert [s.step.title for s in steps] == ["Install MangoHud", "Create its configuration file"]

    def test_the_command_creates_the_file_kasual_desktop_reads(self):
        assert MANGOHUD_CONFIG in _report({}, _Hud(available=False)).steps[-1].step.command

    def test_steps_already_taken_are_ticked(self):
        steps = _report({}, _Hud(available=False), _Facts(commands=("mangohud",))).steps
        assert [s.done for s in steps] == [True, False]

    def test_the_trait_selects_the_recipe(self):
        assert NO_HUD_CONFIG in [t for r in all_recipes() for t in r.traits]

    def test_a_configured_mangohud_moves_on_to_the_session(self):
        hud = _Hud(available=False)
        readiness = SetupReadiness(HudInSession(MangoHudSession(lambda: {}), hud), _Facts(), all_recipes())
        hud.available = True
        assert "Only games Kasual Desktop starts" in readiness.report().statuses[0].text
