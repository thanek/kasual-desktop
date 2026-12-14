"""Where Kasual Desktop listens on the session bus, as both it and its apps address it."""

SERVICE = "org.consoledesktop.KasualDesktop"

APPS_PATH = "/Apps"
APPS_INTERFACE = "org.consoledesktop.KasualDesktop.Apps1"
PAD_FRAME_SIGNAL = "PadFrame"
PAD_CHANGED_SIGNAL = "PadChanged"
PAD_HOLDER_SIGNAL = "PadHolder"
SHOW_HINTS_METHOD = "ShowHints"
HIDE_HINTS_METHOD = "HideHints"
KEYS_USED_METHOD = "KeysUsed"
