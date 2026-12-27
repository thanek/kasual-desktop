"""The virtual pad this system can plug in."""

import sys

if sys.platform == 'win32':
    from tests.behavioral.harness.vigem_pad import VigemPad as VirtualPad
else:
    from tests.behavioral.harness.virtual_pad import VirtualPad

__all__ = ['VirtualPad']
