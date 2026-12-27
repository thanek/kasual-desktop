"""The playback devices of Windows, reached through Core Audio."""

import threading

import comtypes
from comtypes import GUID
from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
from pycaw.api.mmdeviceapi.depend import PROPERTYKEY
from pycaw.constants import DEVICE_STATE, STGM, CLSID_MMDeviceEnumerator, EDataFlow, ERole
from pycaw.pycaw import AudioUtilities

_FRIENDLY_NAME = PROPERTYKEY(GUID("{a45c254e-df1c-4efd-8020-67d146a850e0}"), 14)

_this_thread = threading.local()


def playing_devices() -> dict[str, str]:
    found = _enumerator().EnumAudioEndpoints(EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value)
    devices = (found.Item(index) for index in range(found.GetCount()))
    return {device.GetId(): _name_of(device) for device in devices}


def default_device_id() -> str:
    return _enumerator().GetDefaultAudioEndpoint(
        EDataFlow.eRender.value, ERole.eMultimedia.value).GetId()


def make_default(device_id: str) -> None:
    _use_com_on_this_thread()
    everything_but_calls = [ERole.eConsole, ERole.eMultimedia]
    AudioUtilities.SetDefaultDevice(device_id, everything_but_calls)


def _enumerator():
    _use_com_on_this_thread()
    return comtypes.CoCreateInstance(
        CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, comtypes.CLSCTX_INPROC_SERVER)


def _use_com_on_this_thread() -> None:
    if not getattr(_this_thread, "uses_com", False):
        comtypes.CoInitialize()
        _this_thread.uses_com = True


def _name_of(device) -> str:
    value = device.OpenPropertyStore(STGM.STGM_READ.value).GetValue(_FRIENDLY_NAME)
    try:
        return value.GetValue()
    finally:
        value.clear()
