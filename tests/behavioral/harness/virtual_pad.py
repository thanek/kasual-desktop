"""Virtual gamepad for behavioral tests — an evdev UInput device shaped like one of
the real pads Kasual Desktop has to read (an Xbox 360 pad by default).

Steam never reads this device: KD grabs it exclusively and re-emits it as
`kasual-vpad`, and that is the pad every launched application sees. (Steam does
*notice* it, takes the vendor/product ids at face value, and logs a
`hid_read failure` when the hidraw node a real pad would have is not there.
Harmless, but it is why those ids are not evidence of anything.)

KD grabs whichever matching device it finds first, so physical pads must stay
disconnected. It picks this one up on its device scan, whether it was already
running or not. The names must stay distinct from KD's own re-emitter
("kasual-vpad").
"""

import time
from dataclasses import dataclass

from evdev import AbsInfo, UInput, ecodes as e


@dataclass(frozen=True)
class Directions:
    x: int
    y: int
    low: int
    rest: int
    high: int


@dataclass(frozen=True)
class Pull:
    axis: int
    rest: int
    full: int


@dataclass(frozen=True)
class PadProfile:
    name: str
    vendor: int
    product: int
    capabilities: dict
    south: int
    east: int
    north: int
    west: int
    dpad: Directions
    stick: Directions | None
    right_stick: Directions | None = None
    right_trigger: Pull | None = None


def _span(low: int, high: int, rest: int) -> AbsInfo:
    return AbsInfo(value=rest, min=low, max=high, fuzz=0, flat=0, resolution=0)


_HAT = _span(-1, 1, 0)
_XBOX_STICK = AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=128, resolution=0)
_BYTE_STICK = _span(0, 255, 128)
_BYTE_TRIGGER = _span(0, 255, 0)

_POSITIONAL_FACE_BUTTONS = [e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST]
_HAT_DPAD = Directions(e.ABS_HAT0X, e.ABS_HAT0Y, -1, 0, 1)

XBOX_360 = PadProfile(
    name='behavioral-test-pad',
    vendor=0x045e, product=0x028e,
    capabilities={
        e.EV_KEY: _POSITIONAL_FACE_BUTTONS + [
            e.BTN_TL, e.BTN_TR, e.BTN_SELECT, e.BTN_START,
            e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR,
        ],
        e.EV_ABS: [
            (e.ABS_X, _XBOX_STICK), (e.ABS_Y, _XBOX_STICK),
            (e.ABS_RX, _XBOX_STICK), (e.ABS_RY, _XBOX_STICK),
            (e.ABS_Z, _BYTE_TRIGGER), (e.ABS_RZ, _BYTE_TRIGGER),
            (e.ABS_HAT0X, _HAT), (e.ABS_HAT0Y, _HAT),
        ],
    },
    south=e.BTN_A, east=e.BTN_B, north=e.BTN_Y, west=e.BTN_X,
    dpad=_HAT_DPAD,
    stick=Directions(e.ABS_X, e.ABS_Y, -32768, 0, 32767),
    right_stick=Directions(e.ABS_RX, e.ABS_RY, -32768, 0, 32767),
    right_trigger=Pull(e.ABS_RZ, 0, 255),
)

DUALSHOCK_4 = PadProfile(
    name='behavioral-test-ds4',
    vendor=0x054c, product=0x05c4,
    capabilities={
        e.EV_KEY: _POSITIONAL_FACE_BUTTONS + [
            e.BTN_TL, e.BTN_TR, e.BTN_TL2, e.BTN_TR2, e.BTN_SELECT, e.BTN_START,
            e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR,
        ],
        e.EV_ABS: [
            (e.ABS_X, _BYTE_STICK), (e.ABS_Y, _BYTE_STICK),
            (e.ABS_RX, _BYTE_STICK), (e.ABS_RY, _BYTE_STICK),
            (e.ABS_Z, _BYTE_TRIGGER), (e.ABS_RZ, _BYTE_TRIGGER),
            (e.ABS_HAT0X, _HAT), (e.ABS_HAT0Y, _HAT),
        ],
    },
    south=e.BTN_SOUTH, east=e.BTN_EAST, north=e.BTN_NORTH, west=e.BTN_WEST,
    dpad=_HAT_DPAD,
    stick=Directions(e.ABS_X, e.ABS_Y, 0, 128, 255),
)

_GENERIC_USB_PAD_CAPABILITIES = {
    e.EV_KEY: [
        e.BTN_JOYSTICK, e.BTN_THUMB, e.BTN_THUMB2, e.BTN_TOP, e.BTN_TOP2, e.BTN_PINKIE,
        e.BTN_BASE, e.BTN_BASE2, e.BTN_BASE3, e.BTN_BASE4, e.BTN_BASE5, e.BTN_BASE6,
    ],
    e.EV_ABS: [
        (e.ABS_X, _BYTE_STICK), (e.ABS_Y, _BYTE_STICK),
        (e.ABS_Z, _BYTE_STICK), (e.ABS_RZ, _BYTE_STICK),
        (e.ABS_HAT0X, _HAT), (e.ABS_HAT0Y, _HAT),
    ],
}

GENERIC_ANALOG = PadProfile(
    name='behavioral-test-generic-analog',
    vendor=0x0e8f, product=0x0003,
    capabilities=_GENERIC_USB_PAD_CAPABILITIES,
    south=e.BTN_THUMB2, east=e.BTN_THUMB, north=e.BTN_JOYSTICK, west=e.BTN_TOP,
    dpad=_HAT_DPAD,
    stick=Directions(e.ABS_X, e.ABS_Y, 0, 128, 255),
)

GENERIC_DIGITAL = PadProfile(
    name='behavioral-test-generic-digital',
    vendor=0x0e8f, product=0x0003,
    capabilities=_GENERIC_USB_PAD_CAPABILITIES,
    south=e.BTN_THUMB2, east=e.BTN_THUMB, north=e.BTN_JOYSTICK, west=e.BTN_TOP,
    dpad=Directions(e.ABS_X, e.ABS_Y, 0, 127, 255),
    stick=None,
)

LOGITECH_F310_D_MODE = PadProfile(
    name='behavioral-test-f310-d-mode',
    vendor=0x046d, product=0xc216,
    capabilities=_GENERIC_USB_PAD_CAPABILITIES,
    south=e.BTN_THUMB, east=e.BTN_THUMB2, north=e.BTN_TOP, west=e.BTN_JOYSTICK,
    dpad=_HAT_DPAD,
    stick=Directions(e.ABS_X, e.ABS_Y, 0, 128, 255),
)

EIGHTBITDO_PRO_2_D_MODE = PadProfile(
    name='behavioral-test-8bitdo-pro-2-d-mode',
    vendor=0x2dc8, product=0x6006,
    capabilities={
        e.EV_KEY: list(range(e.BTN_SOUTH, e.BTN_THUMBR + 1)),
        e.EV_ABS: [
            (e.ABS_X, _BYTE_STICK), (e.ABS_Y, _BYTE_STICK),
            (e.ABS_Z, _BYTE_STICK), (e.ABS_RZ, _BYTE_STICK),
            (e.ABS_GAS, _BYTE_TRIGGER), (e.ABS_BRAKE, _BYTE_TRIGGER),
            (e.ABS_HAT0X, _HAT), (e.ABS_HAT0Y, _HAT),
        ],
    },
    south=e.BTN_B, east=e.BTN_A, north=e.BTN_X, west=e.BTN_Y,
    dpad=_HAT_DPAD,
    stick=Directions(e.ABS_X, e.ABS_Y, 0, 128, 255),
)

NAMES = frozenset(p.name for p in (
    XBOX_360, DUALSHOCK_4, GENERIC_ANALOG, GENERIC_DIGITAL, LOGITECH_F310_D_MODE, EIGHTBITDO_PRO_2_D_MODE,
))

_UDEV_SETTLE_S = 0.5
_RIGHT_STICK_HOLD_S = 0.2


class VirtualPad:
    def __init__(self, profile: PadProfile = XBOX_360) -> None:
        self.profile = profile
        self._ui = UInput(
            profile.capabilities, name=profile.name,
            vendor=profile.vendor, product=profile.product, version=0x110,
        )
        # Every press, for the artifact: "the press did nothing" is only a claim until
        # it can be lined up against what the app said before and after it.
        self.presses: list[dict] = []
        time.sleep(_UDEV_SETTLE_S)

    def _record(self, what: str) -> None:
        self.presses.append({'at': time.time(), 'press': what})

    @staticmethod
    def _name(code: int, table: dict) -> str:
        name = table.get(code, code)
        return name[-1] if isinstance(name, (list, tuple)) else str(name)

    @property
    def device_path(self) -> str:
        return getattr(self._ui.device, 'path', '?')

    def close(self) -> None:
        """Unplugging the pad is also how the teardown minimizes KD, so this runs
        once from there and again from the run's finally."""
        if self._ui is not None:
            self._ui.close()
            self._ui = None

    # ── buttons ──────────────────────────────────────────────────────────────

    def hold(self, button: int, seconds: float) -> None:
        self._record(f'{self._name(button, e.BTN)} for {seconds}s')
        self._ui.write(e.EV_KEY, button, 1)
        self._ui.syn()
        time.sleep(seconds)
        self._ui.write(e.EV_KEY, button, 0)
        self._ui.syn()

    def press(self, button: int, hold_s: float = 0.08) -> None:
        self.hold(button, hold_s)
        time.sleep(0.15)

    def confirm(self) -> None:
        self.press(self.profile.south)

    def back(self, hold_s: float = 0.08) -> None:
        self.press(self.profile.east, hold_s)

    def north(self) -> None:
        self.press(self.profile.north)

    def west(self) -> None:
        self.press(self.profile.west)

    def tile_menu(self) -> None:
        self.north()

    def home(self) -> None:
        """A short press — KD keeps the *hold* for itself over an app that asked for
        Home held, so this one is the app's (in Steam: its main menu)."""
        self.press(e.BTN_MODE)

    def hold_home(self, seconds: float = 1.2) -> None:
        self.hold(e.BTN_MODE, seconds)

    # ── d-pad and left stick ─────────────────────────────────────────────────

    def _nudge(self, axis: int, value: int, rest: int, hold_s: float = 0.08) -> None:
        self._record(f'{self._name(axis, e.ABS)} {value}')
        self._ui.write(e.EV_ABS, axis, value)
        self._ui.syn()
        time.sleep(hold_s)
        self._ui.write(e.EV_ABS, axis, rest)
        self._ui.syn()
        time.sleep(0.15)

    def left(self) -> None:
        dpad = self.profile.dpad
        self._nudge(dpad.x, dpad.low, dpad.rest)

    def right(self) -> None:
        dpad = self.profile.dpad
        self._nudge(dpad.x, dpad.high, dpad.rest)

    def up(self) -> None:
        dpad = self.profile.dpad
        self._nudge(dpad.y, dpad.low, dpad.rest)

    def down(self) -> None:
        dpad = self.profile.dpad
        self._nudge(dpad.y, dpad.high, dpad.rest)

    def stick_left(self) -> None:
        stick = self.profile.stick
        self._nudge(stick.x, stick.low, stick.rest)

    def stick_right(self) -> None:
        stick = self.profile.stick
        self._nudge(stick.x, stick.high, stick.rest)

    def left_bumper(self) -> None:
        self.press(e.BTN_TL)

    def right_trigger(self) -> None:
        pull = self.profile.right_trigger
        self._nudge(pull.axis, pull.full, pull.rest)

    def _tilt_right_stick(self, axis: int, value: int, rest: int) -> None:
        self._nudge(axis, value, rest, hold_s=_RIGHT_STICK_HOLD_S)

    def right_stick_left(self) -> None:
        stick = self.profile.right_stick
        self._tilt_right_stick(stick.x, stick.low, stick.rest)

    def right_stick_right(self) -> None:
        stick = self.profile.right_stick
        self._tilt_right_stick(stick.x, stick.high, stick.rest)

    def right_stick_up(self) -> None:
        stick = self.profile.right_stick
        self._tilt_right_stick(stick.y, stick.low, stick.rest)

    def right_stick_down(self) -> None:
        stick = self.profile.right_stick
        self._tilt_right_stick(stick.y, stick.high, stick.rest)
