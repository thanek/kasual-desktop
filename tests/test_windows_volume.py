import sys
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows Core Audio / pycaw adapter; Windows-only",
)

from domain.system.volume import Volume
from infrastructure.windows.audio.volume import WindowsVolumeControl


def _mock_pycaw(scalar=0.5):
    """Build a pycaw.pycaw module mock whose AudioUtilities.GetSpeakers()
    .EndpointVolume reports the given master scalar.

    The production code does ``from pycaw.pycaw import AudioUtilities``, so the
    mock must expose ``AudioUtilities`` directly on the ``pycaw.pycaw`` module
    (not nested under a ``pycaw`` attribute)."""
    pycaw_mod = MagicMock()
    endpoint = MagicMock()
    endpoint.GetMasterVolumeLevelScalar.return_value = scalar
    pycaw_mod.AudioUtilities.GetSpeakers.return_value.EndpointVolume = endpoint
    return pycaw_mod, endpoint


class TestGet:
    def test_returns_volume_scaled_to_int(self):
        pycaw_mod, _ = _mock_pycaw(scalar=0.42)
        with patch.dict("sys.modules", {"pycaw.pycaw": pycaw_mod}):
            assert WindowsVolumeControl().get().value == 42

    def test_rounds_to_nearest_int(self):
        pycaw_mod, _ = _mock_pycaw(scalar=0.555)
        with patch.dict("sys.modules", {"pycaw.pycaw": pycaw_mod}):
            assert WindowsVolumeControl().get().value == 56   # round(55.5)

    def test_default_on_error(self):
        # An exception (e.g. no audio device) → default volume, endpoint reset.
        pycaw_mod = MagicMock()
        pycaw_mod.pycaw.AudioUtilities.GetSpeakers.side_effect = OSError
        with patch.dict("sys.modules", {"pycaw.pycaw": pycaw_mod}):
            ctrl = WindowsVolumeControl()
            assert ctrl.get() == Volume(Volume.DEFAULT)
        # The cached endpoint is cleared so the next call re-acquires.
        assert ctrl._endpoint is None


class TestSet:


    def test_swallows_persistent_failure(self):
        # Both calls raise — the second is logged as error, not re-raised.
        pycaw_mod, endpoint = _mock_pycaw()
        endpoint.SetMasterVolumeLevelScalar.side_effect = [OSError, OSError]
        with patch.dict("sys.modules", {"pycaw.pycaw": pycaw_mod}):
            WindowsVolumeControl().set(Volume(50))   # must not raise
