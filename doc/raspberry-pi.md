# Raspberry Pi OS

Raspberry Pi OS draws its desktop on **labwc** (**wayfire** before the 2024
switch), both of them wlroots compositors - so Kasual Desktop's layer-shell
surfaces work there as they do on Sway. Neither has an IPC CLI, though, so the
window list and the switching come from the `wlr-foreign-toplevel-management`
protocol, which Kasual Desktop speaks over a Wayland connection of its own. That
is the same protocol the `wf-panel-pi` taskbar is built on.

Checked on a Raspberry Pi 4 (4 GB) with Raspberry Pi OS based on Debian 13 and
labwc 0.20; wayfire has not been run on hardware yet. On another setup start with
the probe, which says in one command whether the compositor can be driven at all:

```bash
python3 tools/probe_foreign_toplevel.py
```

It prints the compositor's globals and then every window it reports, with the pid
Kasual Desktop resolves for it.

Install the same Debian packages as any other Debian/Ubuntu host (see
[development.md](development.md#dependencies)); all of them are built for arm64:

```bash
sudo apt install python3-pyqt6 python3-pyqt6.sip python3-pyqt6.qtmultimedia \
    python3-pyqt6.qtwebengine python3-qtawesome python3-evdev python3-xlib \
    layer-shell-qt qt6-wayland brightnessctl
```

What to expect on a Pi:

- **A window's process is a guess.** The protocol names windows (`app_id`) but
  never says whose process they are, so Kasual Desktop matches the app id against
  `/proc`. A window it cannot attribute still gets a tile; what it loses is being
  minimized when you leave the app it belongs to.
- **The wallpaper comes from the Raspberry Pi desktop** - the `wallpaper=` of
  pcmanfm's profile - else from `<config>/wallpaper` like anywhere else.
- **No MangoHud**, so the in-game HUD toggle stays hidden.
- **QtWebEngine is heavy on a Pi.** The bundled YouTube app runs, but expect a Pi
  5 for anything comfortable.
- **The screensaver is not held off.** The Raspberry Pi session runs no
  `org.freedesktop.ScreenSaver` service, so the inhibition Kasual Desktop takes
  everywhere else does nothing here.
- **Older models are out.** Kasual Desktop needs Wayland; a Pi running the X11
  session is not supported.

