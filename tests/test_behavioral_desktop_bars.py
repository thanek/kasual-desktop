from tests.behavioral.harness.desktop_bars import bars_over_kd

_KD_SCREEN = {'x': 0, 'y': 720, 'width': 2560, 'height': 1440}
_BAR_ON_KD_SCREEN = {'x': 0, 'y': 720, 'width': 2560, 'height': 32}
_BAR_ON_OTHER_SCREEN = {'x': 2560, 'y': 0, 'width': 3840, 'height': 32}


def _shell_state(*panels: dict) -> dict:
    return {
        'appClass': 'kasual-desktop',
        'stack': [
            {'wm_class': 'com.rastersoft.ding', 'title': 'Desktop Icons', 'frame': _BAR_ON_OTHER_SCREEN},
            {'wm_class': 'kasual-desktop', 'title': 'Kasual Desktop', 'frame': _KD_SCREEN},
        ],
        'panels': list(panels),
    }


def _bar(place: dict, visible: bool) -> dict:
    return {'name': 'panelBox', 'visible': visible, **place}


def test_visible_bar_on_kd_screen_is_over_kd():
    assert bars_over_kd(_shell_state(_bar(_BAR_ON_KD_SCREEN, visible=True))) == ['panelBox']


def test_hidden_bar_on_kd_screen_is_not_over_kd():
    assert bars_over_kd(_shell_state(_bar(_BAR_ON_KD_SCREEN, visible=False))) == []


def test_bar_on_another_screen_is_not_over_kd():
    assert bars_over_kd(_shell_state(_bar(_BAR_ON_OTHER_SCREEN, visible=True))) == []
