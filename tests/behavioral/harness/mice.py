"""The virtual mouse this system can move."""

import sys

if sys.platform == 'win32':
    from tests.behavioral.harness.windows_mouse import WindowsMouse as VirtualMouse
else:
    from tests.behavioral.harness.virtual_mouse import VirtualMouse

__all__ = ['VirtualMouse']
