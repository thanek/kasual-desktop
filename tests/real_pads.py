"""The evdev capabilities of real pads, as pad_probe.py read them off the hardware.

XBOX_OVER_BLUETOOTH, DUALSHOCK_3 and the pads below them come from the kernel drivers and the SDL
mappings instead.
"""

from evdev import AbsInfo, ecodes as e


def _span(low: int, high: int, rest: int = 0) -> AbsInfo:
    return AbsInfo(value=rest, min=low, max=high, fuzz=0, flat=0, resolution=0)


_XBOX_STICK = _span(-32768, 32767)
_NINTENDO_STICK = _span(-32767, 32767)
_BYTE_STICK = _span(0, 255, 128)
_BYTE_TRIGGER = _span(0, 255)
_WORD_STICK = _span(0, 65535, 32768)
_TEN_BIT_TRIGGER = _span(0, 1023)
_HAT = _span(-1, 1)

_HATS = [(e.ABS_HAT0X, _HAT), (e.ABS_HAT0Y, _HAT)]
_FACE = [e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST]

XPAD_8BITDO_ULTIMATE = {
    e.EV_KEY: _FACE + [e.BTN_TL, e.BTN_TR, e.BTN_SELECT, e.BTN_START, e.BTN_MODE,
                       e.BTN_THUMBL, e.BTN_THUMBR],
    e.EV_ABS: [(e.ABS_X, _XBOX_STICK), (e.ABS_Y, _XBOX_STICK),
               (e.ABS_RX, _XBOX_STICK), (e.ABS_RY, _XBOX_STICK),
               (e.ABS_Z, _BYTE_TRIGGER), (e.ABS_RZ, _BYTE_TRIGGER)] + _HATS,
}

DUALSHOCK_4 = {
    e.EV_KEY: _FACE + [e.BTN_TL, e.BTN_TR, e.BTN_TL2, e.BTN_TR2, e.BTN_SELECT,
                       e.BTN_START, e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR],
    e.EV_ABS: [(e.ABS_X, _BYTE_STICK), (e.ABS_Y, _BYTE_STICK),
               (e.ABS_RX, _BYTE_STICK), (e.ABS_RY, _BYTE_STICK),
               (e.ABS_Z, _BYTE_TRIGGER), (e.ABS_RZ, _BYTE_TRIGGER)] + _HATS,
}

PRO_CONTROLLER = {
    e.EV_KEY: _FACE + [e.BTN_Z, e.BTN_TL, e.BTN_TR, e.BTN_TL2, e.BTN_TR2, e.BTN_SELECT,
                       e.BTN_START, e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR],
    e.EV_ABS: [(e.ABS_X, _NINTENDO_STICK), (e.ABS_Y, _NINTENDO_STICK),
               (e.ABS_RX, _NINTENDO_STICK), (e.ABS_RY, _NINTENDO_STICK)] + _HATS,
}

GENERIC_USB_PAD = {
    e.EV_KEY: [e.BTN_JOYSTICK, e.BTN_THUMB, e.BTN_THUMB2, e.BTN_TOP, e.BTN_TOP2,
               e.BTN_PINKIE, e.BTN_BASE, e.BTN_BASE2, e.BTN_BASE3, e.BTN_BASE4,
               e.BTN_BASE5, e.BTN_BASE6],
    e.EV_ABS: [(e.ABS_X, _BYTE_STICK), (e.ABS_Y, _BYTE_STICK),
               (e.ABS_Z, _BYTE_STICK), (e.ABS_RZ, _BYTE_STICK)] + _HATS,
}

XBOX_OVER_BLUETOOTH = {
    e.EV_KEY: _FACE + [e.BTN_C, e.BTN_Z, e.BTN_TL, e.BTN_TR, e.BTN_SELECT, e.BTN_START,
                       e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR],
    e.EV_ABS: [(e.ABS_X, _WORD_STICK), (e.ABS_Y, _WORD_STICK),
               (e.ABS_Z, _WORD_STICK), (e.ABS_RZ, _WORD_STICK),
               (e.ABS_GAS, _TEN_BIT_TRIGGER), (e.ABS_BRAKE, _TEN_BIT_TRIGGER)] + _HATS,
}

DUALSHOCK_3 = {
    e.EV_KEY: _FACE + [e.BTN_TL, e.BTN_TR, e.BTN_TL2, e.BTN_TR2, e.BTN_SELECT, e.BTN_START,
                       e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR, e.BTN_DPAD_UP,
                       e.BTN_DPAD_DOWN, e.BTN_DPAD_LEFT, e.BTN_DPAD_RIGHT],
    e.EV_ABS: [(e.ABS_X, _BYTE_STICK), (e.ABS_Y, _BYTE_STICK),
               (e.ABS_RX, _BYTE_STICK), (e.ABS_RY, _BYTE_STICK),
               (e.ABS_Z, _BYTE_TRIGGER), (e.ABS_RZ, _BYTE_TRIGGER)],
}

KEYBOARD_WITH_GAMEPAD_KEYS = {
    e.EV_KEY: [e.KEY_A, e.KEY_ESC] + _FACE,
}

_HID_GAMEPAD_KEYS = list(range(e.BTN_SOUTH, e.BTN_THUMBR + 1))

LOGITECH_F310_IN_D_MODE = GENERIC_USB_PAD

HORI_LICENSED_BY_SONY = {
    e.EV_KEY: _HID_GAMEPAD_KEYS[:14],
    e.EV_ABS: [(e.ABS_X, _BYTE_STICK), (e.ABS_Y, _BYTE_STICK),
               (e.ABS_Z, _BYTE_STICK), (e.ABS_RZ, _BYTE_STICK),
               (e.ABS_RX, _BYTE_TRIGGER), (e.ABS_RY, _BYTE_TRIGGER)] + _HATS,
}

EIGHTBITDO_PRO_2_IN_D_MODE = {
    e.EV_KEY: _HID_GAMEPAD_KEYS,
    e.EV_ABS: [(e.ABS_X, _BYTE_STICK), (e.ABS_Y, _BYTE_STICK),
               (e.ABS_Z, _BYTE_STICK), (e.ABS_RZ, _BYTE_STICK),
               (e.ABS_GAS, _BYTE_TRIGGER), (e.ABS_BRAKE, _BYTE_TRIGGER)] + _HATS,
}

HORIPAD_STEAM = EIGHTBITDO_PRO_2_IN_D_MODE
