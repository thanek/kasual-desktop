import sys
from unittest.mock import MagicMock, patch

import pytest

if sys.platform != "win32":
    pytest.skip("Windows-only test; needs ctypes.windll", allow_module_level=True)

from domain.system.brightness import Brightness
from infrastructure.windows.display.brightness import (
    _build_ramp, _collect_monitor_dcs, _GammaRampBrightnessControl,
    _SbcBrightnessControl, WindowsBrightnessControl,
)


class TestBuildRamp:
    def test_100_percent_is_identity(self):
        # 100% → gamma 1.0 → val = (i/255)^1 * 65535 = i * 257.
        ramp = _build_ramp(100)
        for i in range(256):
            assert ramp.red[i] == i * 257
            assert ramp.green[i] == i * 257
            assert ramp.blue[i] == i * 257

    def test_50_percent_uses_gamma_2(self):
        # gamma = 100/50 = 2.0; val = (i/255)^2 * 65535.
        ramp = _build_ramp(50)
        for i in range(256):
            expected = int(round((i / 255.0) ** 2.0 * 65535))
            assert ramp.red[i] == expected

    def test_25_percent_uses_gamma_4(self):
        ramp = _build_ramp(25)
        for i in range(256):
            expected = int(round((i / 255.0) ** 4.0 * 65535))
            assert ramp.red[i] == expected

    def test_clamps_to_minimum_1(self):
        # 0% would be a black screen; the function clamps to 1%.
        ramp = _build_ramp(0)
        # gamma = 100/1 = 100.0; just verify it doesn't divide by zero and
        # produces a valid LUT.
        for i in range(256):
            assert 0 <= ramp.red[i] <= 65535

    def test_clamps_to_maximum_100(self):
        # 150% clamps to 100% (identity).
        ramp = _build_ramp(150)
        for i in range(256):
            assert ramp.red[i] == i * 257

    def test_monotonically_non_decreasing(self):
        # A gamma ramp must be monotonic so the LUT doesn't invert tones.
        for percent in (10, 25, 50, 70, 100):
            ramp = _build_ramp(percent)
            values = [ramp.red[i] for i in range(256)]
            assert values == sorted(values), f"non-monotonic at {percent}%"

    def test_channels_identical(self):
        # A neutral grey ramp: red == green == blue.
        for percent in (25, 50, 100):
            ramp = _build_ramp(percent)
            assert list(ramp.red) == list(ramp.green) == list(ramp.blue)

    def test_endpoints(self):
        # i=0 → 0, i=255 → 65535 for any gamma (the curve anchors at the ends).
        for percent in (1, 25, 50, 100):
            ramp = _build_ramp(percent)
            assert ramp.red[0] == 0
            assert ramp.red[255] == 65535


class TestBackendSelection:
    def test_uses_sbc_when_probe_succeeds(self):
        sbc_ctrl = MagicMock()
        with patch("infrastructure.windows.display.brightness._probe_sbc",
                   return_value=sbc_ctrl):
            ctrl = WindowsBrightnessControl()
        assert ctrl._backend is sbc_ctrl

    def test_falls_back_to_gamma_ramp_when_sbc_unavailable(self):
        with patch("infrastructure.windows.display.brightness._probe_sbc",
                   return_value=None):
            ctrl = WindowsBrightnessControl()
        assert isinstance(ctrl._backend, _GammaRampBrightnessControl)

    def test_get_delegates_to_backend(self):
        sbc_ctrl = MagicMock()
        sbc_ctrl.get.return_value = Brightness(42)
        with patch("infrastructure.windows.display.brightness._probe_sbc",
                   return_value=sbc_ctrl):
            ctrl = WindowsBrightnessControl()
        assert ctrl.get().value == 42


    def test_is_controllable_delegates_to_backend(self):
        sbc_ctrl = MagicMock()
        sbc_ctrl.is_controllable.return_value = True
        with patch("infrastructure.windows.display.brightness._probe_sbc",
                   return_value=sbc_ctrl):
            ctrl = WindowsBrightnessControl()
        assert ctrl.is_controllable() is True

    def test_gamma_ramp_is_always_controllable(self):
        # The gamma-ramp LUT dims every display, so the slider is never dead.
        assert _GammaRampBrightnessControl().is_controllable() is True


class TestSbcBrightnessControl:
    def test_get_reads_sbc_value(self):
        sbc_mod = MagicMock()
        sbc_mod.get_brightness.return_value = [42]
        # The production code does `import screen_brightness_control as sbc`
        # inside the method. Patch sys.modules BEFORE constructing the control
        # so the import resolves to the mock (not the real, broken-on-this-
        # monitor sbc).
        with patch.dict("sys.modules",
                        {"screen_brightness_control": sbc_mod}):
            ctrl = _SbcBrightnessControl(current=50)
            result = ctrl.get()
        assert result.value == 42

    def test_get_falls_back_to_cached_on_error(self):
        sbc_mod = MagicMock()
        sbc_mod.get_brightness.side_effect = OSError("no DDC/CI")
        with patch.dict("sys.modules",
                        {"screen_brightness_control": sbc_mod}):
            ctrl = _SbcBrightnessControl(current=50)
            result = ctrl.get()
        assert result.value == 50   # cached value preserved


    def test_set_swallows_error(self):
        sbc_mod = MagicMock()
        sbc_mod.set_brightness.side_effect = OSError("no DDC/CI")
        with patch.dict("sys.modules",
                        {"screen_brightness_control": sbc_mod}):
            ctrl = _SbcBrightnessControl(current=50)
            ctrl.set(Brightness(70))   # must not raise
        assert ctrl._current == 50   # unchanged on failure


class TestGammaRampBrightnessControl:
    def test_get_returns_current(self):
        ctrl = _GammaRampBrightnessControl()
        assert ctrl.get().value == 100   # starts at identity


    def test_rejected_ramp_holds_last_level(self):
        ctrl = _GammaRampBrightnessControl()
        with patch("infrastructure.windows.display.brightness._collect_monitor_dcs",
                   return_value=[0x10]), \
             patch("infrastructure.windows.display.brightness.gdi32") as gdi32, \
             patch("infrastructure.windows.display.brightness._build_ramp"), \
             patch("infrastructure.windows.display.brightness.ctypes.byref", lambda o: o):
            gdi32.SetDeviceGammaRamp.return_value = 0   # rejected
            ctrl.set(Brightness(30))
        # Screen held at last accepted level (100 — the identity start).
        assert ctrl.get().value == 100

    def test_no_dcs_warns_and_holds(self):
        ctrl = _GammaRampBrightnessControl()
        with patch("infrastructure.windows.display.brightness._collect_monitor_dcs",
                   return_value=[]):
            ctrl.set(Brightness(50))
        assert ctrl.get().value == 100   # unchanged



    def test_set_swallows_exception(self):
        ctrl = _GammaRampBrightnessControl()
        with patch("infrastructure.windows.display.brightness._collect_monitor_dcs",
                   side_effect=OSError("unexpected")):
            ctrl.set(Brightness(50))   # must not raise
