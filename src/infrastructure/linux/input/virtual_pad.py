"""The gamepad launched apps see in place of the physical one Kasual Desktop holds."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from evdev import AbsInfo, InputDevice, InputEvent, UInput, ecodes

from infrastructure.linux.input.held_pad import HeldPadMark
from infrastructure.linux.input.pad_layout import PadLayout
from infrastructure.linux.input.rumble_relay import RumbleRelay, can_rumble

logger = logging.getLogger(__name__)

VIRTUAL_DEVICE_NAME = "kasual-vpad"


@dataclass(frozen=True)
class PadModel:
    vendor: int
    product: int
    ff_effects_count: int
    capabilities: dict[int, list]


class VirtualPad:
    def __init__(self, uinput: UInput, layout: PadLayout, rumble: RumbleRelay, mark: HeldPadMark,
                 mirrored_model: PadModel) -> None:
        self._uinput = uinput
        self._mark = mark
        self._mirrored_model = mirrored_model
        self._rumble = rumble
        self._layout = layout
        self._held_keys: set[int] = set()
        self._moved_axes: set[int] = set()

    @classmethod
    def mirroring(cls, device: InputDevice, layout: PadLayout) -> VirtualPad:
        uinput = _reemitter_of(device)
        return cls(uinput, layout, RumbleRelay(uinput, device), HeldPadMark.put_on(device.path), _model_of(device))

    def mirrors(self, device: InputDevice) -> bool:
        return _model_of(device) == self._mirrored_model

    def unplug(self) -> None:
        self._rumble.unplug()
        self._mark.take_off()

    def plug_into(self, device: InputDevice) -> None:
        self._rumble.plug_into(device)
        self._mark = HeldPadMark.put_on(device.path)

    def fileno(self) -> int:
        return self._uinput.fileno()

    @property
    def path(self) -> str:
        udev_has_settled = self._uinput.device is not None
        return self._uinput.device.path if udev_has_settled else "?"

    def forward(self, event: InputEvent) -> None:
        self._remember_what_to_let_go_of(event)
        self._uinput.write(event.type, event.code, event.value)

    def end_frame(self) -> None:
        self._uinput.syn()

    def click(self, key: int) -> None:
        for value in (1, 0):
            self._uinput.write(ecodes.EV_KEY, key, value)
            self._uinput.syn()

    def let_go(self) -> list[InputEvent]:
        released = [_event(ecodes.EV_KEY, key, 0) for key in self._held_keys]
        centred = [_event(ecodes.EV_ABS, axis, self._layout.analogs[axis].resting_value)
                   for axis in self._moved_axes]
        let_go_of = released + centred
        for event in let_go_of:
            self._uinput.write(event.type, event.code, event.value)
        if let_go_of:
            self._uinput.syn()
        self._held_keys.clear()
        self._moved_axes.clear()
        return let_go_of

    def relay_rumble(self) -> None:
        self._rumble.relay_pending()

    def answer_unannounced_rumble(self) -> None:
        self._rumble.answer_unannounced()

    def close(self) -> None:
        try:
            _destroy_and_only_then_close_the_node(self._uinput)
        except Exception as exc:
            logger.debug("Closing virtual pad failed: %s", exc)
        self._mark.take_off()

    def _remember_what_to_let_go_of(self, event: InputEvent) -> None:
        if event.type == ecodes.EV_KEY:
            if event.value:
                self._held_keys.add(event.code)
            else:
                self._held_keys.discard(event.code)
        elif event.type == ecodes.EV_ABS and event.code in self._layout.analogs:
            self._moved_axes.add(event.code)


def _reemitter_of(device: InputDevice) -> UInput:
    unmirrored_types = (ecodes.EV_SYN,) if can_rumble(device) else (ecodes.EV_SYN, ecodes.EV_FF)
    return UInput.from_device(device, filtered_types=unmirrored_types, name=VIRTUAL_DEVICE_NAME)


def _destroy_and_only_then_close_the_node(uinput: UInput) -> None:
    """A node closed first waits up to 30 s for the vibration request an app has pending."""
    node, uinput.device = uinput.device, None
    uinput.close()
    if node is not None:
        node.close()


def _event(event_type: int, code: int, value: int) -> InputEvent:
    return InputEvent(0, 0, event_type, code, value)


def _model_of(device: InputDevice) -> PadModel:
    capabilities = {
        event_type: [_regardless_of_its_position(code) for code in codes]
        for event_type, codes in device.capabilities().items()
    }
    return PadModel(device.info.vendor, device.info.product, device.ff_effects_count, capabilities)


def _regardless_of_its_position(code: int | tuple[int, AbsInfo]) -> int | tuple[int, AbsInfo]:
    if isinstance(code, tuple):
        axis, info = code
        return axis, info._replace(value=0)
    return code
