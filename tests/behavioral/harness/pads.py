"""The virtual pads this system can plug in."""

import sys

if sys.platform == 'win32':
    from tests.behavioral.harness.vigem_pad import DUALSHOCK_4
    from tests.behavioral.harness.vigem_pad import VigemPad as VirtualPad
    OTHER_THAN_XBOX = (DUALSHOCK_4,)
else:
    from tests.behavioral.harness.virtual_pad import (
        DUALSHOCK_4, EIGHTBITDO_PRO_2_D_MODE, GENERIC_ANALOG, GENERIC_DIGITAL,
        LOGITECH_F310_D_MODE, VirtualPad,
    )
    OTHER_THAN_XBOX = (
        DUALSHOCK_4, GENERIC_ANALOG, GENERIC_DIGITAL, LOGITECH_F310_D_MODE, EIGHTBITDO_PRO_2_D_MODE,
    )

__all__ = ['OTHER_THAN_XBOX', 'VirtualPad']
