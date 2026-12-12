import sys
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows Win32/ctypes adapters; needs ctypes.windll",
)

from infrastructure.windows.power.power import WindowsPowerControl


class TestSuspend:

    def test_swallows_exception(self):
        with patch("infrastructure.windows.power.power.ctypes.windll") as windll:
            windll.powrprof.SetSuspendState.side_effect = OSError
            WindowsPowerControl().suspend()   # must not raise


class TestReboot:


    def test_swallows_exception(self):
        with patch("infrastructure.windows.power.power.subprocess.run",
                   side_effect=OSError):
            WindowsPowerControl().reboot()   # must not raise


class TestPoweroff:

    def test_swallows_exception(self):
        with patch("infrastructure.windows.power.power.subprocess.run",
                   side_effect=OSError):
            WindowsPowerControl().poweroff()   # must not raise
