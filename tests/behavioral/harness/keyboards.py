"""The virtual keyboard this system can press."""

import sys

if sys.platform == 'win32':
    from tests.behavioral.harness.send_input_keyboard import SendInputKeyboard as VirtualKeyboard
else:
    from tests.behavioral.harness.virtual_keyboard import VirtualKeyboard

__all__ = ['VirtualKeyboard']
