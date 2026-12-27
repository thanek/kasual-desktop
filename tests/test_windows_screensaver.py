from infrastructure.windows.display.screensaver import WindowsScreenSaverInhibitor

SCREEN_AND_SYSTEM_HELD = 0x80000003
NOTHING_HELD = 0x80000000


def test_held_once_and_released_once():
    states = []
    inhibitor = WindowsScreenSaverInhibitor(states.append)
    inhibitor.inhibit()
    inhibitor.inhibit()
    inhibitor.release()
    inhibitor.release()
    assert states == [SCREEN_AND_SYSTEM_HELD, NOTHING_HELD]


def test_release_without_a_hold_touches_nothing():
    states = []
    WindowsScreenSaverInhibitor(states.append).release()
    assert states == []


def test_can_be_held_again_after_a_release():
    states = []
    inhibitor = WindowsScreenSaverInhibitor(states.append)
    inhibitor.inhibit()
    inhibitor.release()
    inhibitor.inhibit()
    assert states[-1] == SCREEN_AND_SYSTEM_HELD
