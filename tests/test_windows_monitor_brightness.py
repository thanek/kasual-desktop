import sys
from unittest.mock import patch

import pytest

if sys.platform != "win32":
    pytest.skip("Windows-only test; needs ctypes.WinDLL", allow_module_level=True)

from domain.system.brightness import Brightness
from infrastructure.windows.display import monitor_brightness as mod
from infrastructure.windows.display.monitor_brightness import (
    Backlight, MonitorBrightnessControl, probe_monitors,
)


@pytest.fixture
def monitors(monkeypatch):
    lights = {1: Backlight(75, 100), 2: Backlight(10, 50)}
    monkeypatch.setattr(mod, "_monitors", lambda: iter(lights))
    monkeypatch.setattr(mod, "_read", lights.get)

    def write(monitor: int, value: int) -> bool:
        lights[monitor] = Backlight(value, lights[monitor].maximum)
        return True

    monkeypatch.setattr(mod, "_write", write)
    return lights


def _let_it_write(control: MonitorBrightnessControl) -> None:
    control._debounce.stop()
    control._flush()
    control._writing.result(timeout=5)


def test_every_monitor_is_set_on_its_own_scale(qapp, monitors):
    control = MonitorBrightnessControl(75)
    control.set(Brightness(40))
    _let_it_write(control)
    assert monitors == {1: Backlight(40, 100), 2: Backlight(20, 50)}


def test_a_monitor_changed_with_its_own_buttons_is_read_again(qapp, monitors):
    control = MonitorBrightnessControl(75)
    monitors[1] = Backlight(30, 100)
    assert control.get() == Brightness(30)


def test_the_level_being_set_is_reported_before_the_monitor_takes_it(qapp, monitors):
    control = MonitorBrightnessControl(75)
    control.set(Brightness(40))
    assert control.get() == Brightness(40)


def test_a_level_overtaken_by_a_newer_one_is_not_written(qapp, monitors):
    control = MonitorBrightnessControl(75)
    control.set(Brightness(40))
    control._write_unless_outdated(Brightness(60))
    assert monitors[1] == Backlight(75, 100)


def test_no_answering_monitor_means_no_control(qapp, monitors):
    monitors.update({1: None, 2: None})
    assert probe_monitors() is None


def test_a_monitor_that_misses_a_question_is_asked_again():
    answers = iter([0, 0, 1])
    with patch.object(mod.time, "sleep"):
        assert mod._answers(lambda: next(answers))
