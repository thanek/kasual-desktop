# Architecture

Kasual Desktop runs on two platforms from a single shared core:

- **Linux / Wayland**: renders its UI as overlays above applications, including
  fullscreen games. KDE is the original target; Sway and Hyprland are driven
  through their native IPC; GNOME and Cinnamon are each served by a bundled extension; COSMIC,
  labwc and wayfire through the Wayland toplevel protocols their taskbars use.
  See [compositors.md](compositors.md).
- **Windows 10/11**: runs the same UI as a desktop surface. Its
  installer brings its own Python and Qt.

The cross-platform domain logic and Qt UI are shared; only genuinely OS-specific
pieces (window management, app launching, gamepad, audio, notifications, the
in-game HUD, …) live behind platform adapters.

## Layers

- `src/domain/`: pure problem-domain logic (no Qt, no I/O, no OS specifics).
- `src/infrastructure/common/`: the shared Qt UI (Desktop, overlays, tray) and
  cross-platform config, reused on both platforms via a `DesktopSurface` seam.
- `src/infrastructure/linux/`: DE-independent Linux adapters (audio, network,
  brightness, freedesktop notifications, autostart, the generic `wayland/`
  layer-shell surface and Wayland protocol client, `/proc`, and compositor
  detection).
- `src/infrastructure/kde/`: KDE Plasma adapters (KWin window management, Plasma
  wallpaper, pointer hiding).
- `src/infrastructure/wlroots/`: wlroots adapters: Sway and Hyprland through
  each compositor's native IPC, labwc and wayfire through
  `wlr-foreign-toplevel-management`, plus their wallpaper sources and pointer
  hiding.
- `src/infrastructure/cosmic/`: COSMIC adapters (window management over the
  compositor's toplevel Wayland protocols, cosmic-config wallpaper).
- `src/infrastructure/gnome/`: GNOME adapters (window management, overlay
  stacking, notification popups and pointer hiding over D-Bus to the Kasual
  Helper Shell extension, gsettings wallpaper).
- `src/infrastructure/cinnamon/`: Cinnamon adapters (window management and
  pointer hiding over D-Bus to the Kasual Helper Cinnamon extension, gsettings
  wallpaper).
- `src/infrastructure/windows/`: Windows adapters (Win32 WM, Core Audio, WinRT
  notifications, RTSS HUD, autostart, …).
- `src/main.py`: Linux entry point; `src/windows_main.py`: Windows entry point.
- `lib/kasual_kit/`: code shared by Kasual Desktop and its bundled apps (pad
  interpretation, hint bar, glyphs, palette). See
  [its README](../lib/kasual_kit/README.md).
- `apps/`: the bundled apps (File Browser, web kiosk).
- `packaging/gnome-extension/`: the Kasual Helper GNOME Shell extension.
- `packaging/cinnamon-extension/`: the Kasual Helper Cinnamon extension.
- `packaging/firefox-extension/`: the `kasual-pad` Firefox extension behind the
  YouTube, Netflix, Prime Video, Apple TV, HBO Max, Canal+, Disney+ and Firefox
  tiles.

## Rules between the layers

The Windows adapters and the Linux adapters (`linux/`, `kde/`, `wlroots/`,
`cosmic/`, `gnome/`, `cinnamon/`) never import from each other; the core never imports any of
them. Within Linux, the compositor-specific packages build on the DE-independent
`linux/` package, and the backend is chosen at runtime from the session.

## Gamepad

On Linux Kasual Desktop reads the physical pad through `evdev`, grabs it
exclusively and re-emits it on a virtual `kasual-vpad` device (through
`/dev/uinput`), so the applications it launches still see a controller. A udev
rule hides the physical pad's nodes meanwhile, so they see only that one. A pad that
disconnects and returns within 30 seconds is plugged back into the same `kasual-vpad`,
so a running game keeps its controller. Buttons are normalized by position for every
driver (`xpad`, `playstation`, `nintendo`, generic HID), and the pad's family decides
which glyphs the hint bars show.

The bundled apps do not read `kasual-vpad`: they receive the already normalized
pad from Kasual Desktop over the session bus, through `kasual_kit`. On Windows
every app reads the controller itself through `pygame`, whose SDL mapping
database names the buttons of each model; over a named pipe it only asks Kasual
Desktop which shortcut opens the Home menu, to draw it in its hint bar.

## Tech stack

- **Python 3.11+** (uses `enum.StrEnum`).
- **PyQt6** + **qtawesome**.
- **Linux**: `wlr-layer-shell` (LayerShellQt) on KWin, Sway, Hyprland,
  cosmic-comp, labwc and Muffin, GJS extensions on GNOME and Cinnamon, `evdev`, `python-xlib`.
- **Windows**: `pywin32` (Win32 API), `comtypes` and `pycaw` (Core Audio), `psutil`,
  `screen_brightness_control` (a laptop's own panel), Microsoft `winrt-*` (Action Center notifications), `pygame` (gamepad).
