"""How SDL's controller events become pad frames."""

from unittest.mock import MagicMock, patch

import pytest

pygame = pytest.importorskip("pygame")

from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog, PadFrame
from kasual_kit.pygame_pad import PygamePad
from kasual_kit.pygame_pad_source import _only_what_was_let_go

_THIS_PAD, _OTHER_PAD = 3, 4


class _Bench:
    def __init__(self, sdl, controllers):
        self.sdl = sdl
        self._controllers = controllers
        self.frames, self.families, self.guide, self.disconnections = [], [], [], []
        self.pad = PygamePad(
            on_connected=self.families.append, on_frame=self.frames.append,
            on_guide=self.guide.append, on_disconnected=lambda: self.disconnections.append(True),
        )

    def plug_in(self, name="PS4 Controller", mapped=True):
        self.sdl.joystick.get_count.return_value = 1
        self.sdl.joystick.Joystick.return_value.get_instance_id.return_value = _THIS_PAD
        self.sdl.joystick.Joystick.return_value.get_name.return_value = name
        self._controllers.is_controller.return_value = mapped
        self._controllers.Controller.return_value.name = name
        self.sends()

    def sends(self, *events):
        self.sdl.event.get.return_value = events
        self.pad.poll()


def _event(kind, pad=_THIS_PAD, **details):
    return pygame.event.Event(kind, instance_id=pad, **details)


@pytest.fixture
def bench():
    sdl = MagicMock(error=pygame.error)
    for name in dir(pygame):
        if name.startswith(("JOY", "CONTROLLER")):
            setattr(sdl, name, getattr(pygame, name))
    sdl.joystick.get_count.return_value = 0
    with patch("kasual_kit.pygame_pad.pygame", sdl), \
         patch("kasual_kit.pygame_pad.controller") as controllers:
        yield _Bench(sdl, controllers)


def test_reading_the_pad_keeps_neither_the_screen_nor_the_computer_awake(bench):
    bench.sdl.display.set_allow_screensaver.assert_called_once_with(True)
    bench.sdl.init.assert_not_called()
    bench.sdl.mixer.init.assert_not_called()


def test_playstation_shoulder_is_a_shoulder(bench):
    bench.plug_in()
    bench.sends(_event(pygame.CONTROLLERBUTTONDOWN, button=pygame.CONTROLLER_BUTTON_RIGHTSHOULDER))
    assert bench.frames == [PadFrame(pressed=[PadButton.TR])]
    assert bench.guide == []


def test_guide_is_reported_apart(bench):
    bench.plug_in()
    bench.sends(_event(pygame.CONTROLLERBUTTONDOWN, button=pygame.CONTROLLER_BUTTON_GUIDE),
                _event(pygame.CONTROLLERBUTTONUP, button=pygame.CONTROLLER_BUTTON_GUIDE))
    assert bench.guide == [True, False]
    assert bench.frames == []


def test_dpad_made_of_buttons_tilts_and_recenters(bench):
    bench.plug_in()
    bench.sends(_event(pygame.CONTROLLERBUTTONDOWN, button=pygame.CONTROLLER_BUTTON_DPAD_UP),
                _event(pygame.CONTROLLERBUTTONUP, button=pygame.CONTROLLER_BUTTON_DPAD_UP))
    assert bench.frames == [PadFrame(analogs={PadAnalog.DPAD_Y: -1.0}), PadFrame(analogs={PadAnalog.DPAD_Y: 0.0})]


def test_axes_span_one(bench):
    bench.plug_in()
    bench.sends(_event(pygame.CONTROLLERAXISMOTION, axis=pygame.CONTROLLER_AXIS_LEFTX, value=-32768),
                _event(pygame.CONTROLLERAXISMOTION, axis=pygame.CONTROLLER_AXIS_TRIGGERLEFT, value=32767))
    assert bench.frames == [PadFrame(analogs={PadAnalog.LEFT_X: -1.0}), PadFrame(analogs={PadAnalog.LEFT_TRIGGER: 1.0})]


def test_mapped_pad_is_not_heard_twice(bench):
    bench.plug_in()
    bench.sends(_event(pygame.JOYBUTTONDOWN, button=0))
    assert bench.frames == []


def test_unmapped_pad_is_read_as_an_xbox_one(bench):
    bench.plug_in(name="Generic USB Joystick", mapped=False)
    bench.sends(_event(pygame.JOYBUTTONDOWN, button=5), _event(pygame.JOYBUTTONDOWN, button=10),
                _event(pygame.JOYAXISMOTION, axis=4, value=-1.0))
    assert bench.frames == [PadFrame(pressed=[PadButton.TR]), PadFrame(analogs={PadAnalog.LEFT_TRIGGER: 0.0})]
    assert bench.guide == [True]


def test_vertical_hat_leaves_a_held_stick_alone(bench):
    bench.plug_in(mapped=False)
    bench.sends(_event(pygame.JOYHATMOTION, hat=0, value=(0, 1)))
    assert bench.frames == [PadFrame(analogs={PadAnalog.DPAD_Y: -1.0})]


def test_only_the_adopted_pad_is_heard(bench):
    bench.plug_in()
    bench.sends(_event(pygame.CONTROLLERBUTTONDOWN, pad=_OTHER_PAD, button=pygame.CONTROLLER_BUTTON_A),
                _event(pygame.JOYDEVICEREMOVED, pad=_OTHER_PAD))
    assert (bench.frames, bench.disconnections) == ([], [])


def test_pad_comes_back_after_being_unplugged(bench):
    bench.plug_in()
    bench.sends(_event(pygame.JOYDEVICEREMOVED))
    assert bench.disconnections == [True]
    assert bench.families == [PadFamily.PLAYSTATION, PadFamily.PLAYSTATION]


def test_pad_gone_while_being_opened_is_tried_again(bench):
    bench._controllers.Controller.side_effect = pygame.error("gone")
    bench.plug_in()
    assert bench.families == []
    bench._controllers.Controller.side_effect = None
    bench.sends()
    assert bench.families == [PadFamily.PLAYSTATION]


def test_app_in_the_background_learns_only_what_was_let_go():
    frame = PadFrame(pressed=[PadButton.SOUTH], released=[PadButton.EAST], analogs={PadAnalog.LEFT_X: 0.9})
    assert _only_what_was_let_go(frame) == PadFrame(released=[PadButton.EAST], analogs={PadAnalog.LEFT_X: 0.0})


def test_pressing_the_sticks_in_is_reported(bench):
    bench.plug_in()
    bench.sends(_event(pygame.CONTROLLERBUTTONDOWN, button=pygame.CONTROLLER_BUTTON_LEFTSTICK),
                _event(pygame.CONTROLLERBUTTONDOWN, button=pygame.CONTROLLER_BUTTON_RIGHTSTICK))
    assert bench.frames == [PadFrame(pressed=[PadButton.THUMBL]), PadFrame(pressed=[PadButton.THUMBR])]
