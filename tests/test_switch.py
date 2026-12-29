import pytest

from domain.shared.switch import OfferedSwitch
from tests.test_autostart import FakeAutostart


@pytest.mark.parametrize("enabled", [True, False])
def test_starts_from_the_current_state(enabled):
    assert OfferedSwitch("", FakeAutostart(enabled)).is_on is enabled


def test_changes_nothing_until_applied():
    setting = FakeAutostart()
    OfferedSwitch("", setting).toggle()
    assert setting.changes == []


def test_applies_the_toggled_state():
    setting = FakeAutostart()
    offered = OfferedSwitch("", setting)
    offered.toggle()
    offered.apply()
    assert setting.changes == [True]


@pytest.mark.parametrize("enabled", [True, False])
def test_leaves_an_untouched_setting_alone(enabled):
    setting = FakeAutostart(enabled)
    OfferedSwitch("", setting).apply()
    assert setting.changes == []
