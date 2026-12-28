"""The signed Kasual Desktop Pad, for a Firefox that takes no other."""

from pathlib import Path

SIGNED_PAD_EXTENSION = (Path(__file__).resolve().parents[2]
                        / "packaging" / "firefox-extension" / "signed" / "kasual-pad@consoledesktop.org.xpi")
