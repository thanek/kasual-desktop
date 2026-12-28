"""Windows names the sender of a notification after the Start menu shortcut with the same id, else after Python."""

import ctypes

APP_USER_MODEL_ID = "org.consoledesktop.KasualDesktop"


def introduce_ourselves_to_windows() -> None:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(APP_USER_MODEL_ID))
