# Development

## Linux

### Dependencies

- **A supported Wayland compositor**: KDE Plasma 6 / KWin, Sway, Hyprland,
  COSMIC, labwc or Cinnamon 6 in its Wayland session (via `wlr-layer-shell`), or
  GNOME 45+ (via the bundled Kasual Helper Shell extension). See [compositors.md](compositors.md).
- **Python 3.11+** (the codebase uses `enum.StrEnum`).
- **System Qt + PyQt6 (not pip's bundled PyQt6).** The layer-shell integration
  plugin is version-locked to the system Qt build, so Kasual Desktop must run
  against the distribution's PyQt6; pip's self-contained Qt cannot load it.

`./install.sh` installs the runtime dependencies and the dev/test stack with
apt, dnf or pacman, whichever it finds. By hand:

On **Debian/Ubuntu**:
```bash
sudo apt install python3-pyqt6 python3-pyqt6.sip python3-pyqt6.qtmultimedia \
    python3-qtawesome python3-evdev python3-xlib \
    layer-shell-qt qt6-wayland brightnessctl pulseaudio-utils
```

On **Arch Linux**:
```bash
sudo pacman -S python python-pyqt6 python-qtawesome \
    python-evdev python-xlib layer-shell-qt qt6-wayland brightnessctl libpulse
```

On **Fedora** the qtawesome package is spelled `python3-QtAwesome` (and Qt's
Wayland platform plugin `qt6-qtwayland`).

Other distros: install the equivalent of `python3-pyqt6` (incl. its
`QtMultimedia` module), `python3-qtawesome`, `python3-evdev`,
`python3-xlib`, `layer-shell-qt` (LayerShellQt), `qt6-wayland` and `pactl`.

`brightnessctl` is optional. Kasual Desktop tries the brightness backends in order
and keeps the first one that actually drives a screen: `brightnessctl` (a kernel
backlight, under any DE), then Plasma's power-management D-Bus service (which also
reaches external monitors over DDC). A desktop with neither simply has no
brightness slider in the Home menu.

### LayerShellQt

LayerShellQt must be the Qt 6 build, so on the Debian side Kasual Desktop needs
**Debian 13, Ubuntu 25.04 or newer**, or a distribution based on them; older
releases package it for Qt 5 only. The .deb enforces this with
`layer-shell-qt (>= 6)`.

Without it Kasual Desktop cannot place its own windows, so a run from source
opens a setup card first. The card can be dismissed; Qt binds its shell
integration at startup, so the fix only takes effect on the next run.

### Gamepad permissions

Kasual Desktop reads gamepad input directly via `evdev`, which needs two device
nodes opened to your user:

- **`/dev/input/event*`**: the controller itself, read and grabbed exclusively.
- **`/dev/uinput`**: the virtual gamepad the grabbed input is re-emitted on, so
  the app you launch (Steam and friends) still sees a controller.

Both are required. A grab whose virtual pad cannot be created is rolled back, so
a missing `/dev/uinput` looks exactly like a missing controller. Kasual Desktop
checks this at startup and, when either node is closed to you, opens a card
naming what is missing and the commands that fix it. The same card is available
at any time from the Home menu under **Check gamepad access**.

The packages ship udev rules that grant the active user access through
`uaccess`. Running from source, install the same rules:

```bash
sudo install -Dm644 packaging/99-kasual-desktop.rules /etc/udev/rules.d/99-kasual-desktop.rules
sudo install -Dm644 packaging/61-kasual-desktop-sunshine.rules /etc/udev/rules.d/61-kasual-desktop-sunshine.rules
sudo install -Dm644 packaging/99-kasual-desktop-held-pad.rules /etc/udev/rules.d/99-kasual-desktop-held-pad.rules
sudo install -Dm755 packaging/kasual-desktop-held-pad /usr/lib/udev/kasual-desktop-held-pad
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=input --subsystem-match=misc --subsystem-match=hidraw
```

`99-kasual-desktop.rules` grants joystick and gamepad devices only, never your
keyboard or mouse, and covers `/dev/uinput` as well:

```
SUBSYSTEM=="input", KERNEL=="event*", ENV{ID_INPUT_JOYSTICK}=="1", GROUP="input", MODE="0660", TAG+="uaccess"
SUBSYSTEM=="input", KERNEL=="event*", ENV{ID_INPUT_GAMEPAD}=="1", GROUP="input", MODE="0660", TAG+="uaccess"
KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="input", MODE="0660", TAG+="uaccess", OPTIONS+="static_node=uinput"
```

`61-kasual-desktop-sunshine.rules` matters only when streaming through Sunshine:
its virtual pad also exposes a hidraw node that Steam reads directly, past Kasual
Desktop's grab, so Steam would react to Home menu navigation too. The rule makes
that node root-only, leaving Steam the grabbed pad's `kasual-vpad`.

`99-kasual-desktop-held-pad.rules` moves the grabbed pad's nodes (evdev, joystick
and hidraw) to the root-only `/dev/kasual-desktop` for as long as the
`kasual-held-pad` device marking it exists, so Steam lists one controller instead
of two. The nodes come back when Kasual Desktop quits or crashes. Other pads stay
visible. Without this rule everything works, but Steam also sees the grabbed, silent
pad and hands it to some games.

A blunter alternative is adding your user to the `input` group
(`sudo usermod -aG input $USER`, then log out and back in), which opens every
input device, keyboards included.

### Running from source

```bash
git clone https://github.com/thanek/kasual-desktop.git
cd kasual-desktop
./install.sh
./kasual.sh
```

`kasual.sh` selects the Wayland platform (`QT_QPA_PLATFORM=wayland`) and forces
the system PyQt6 via `PYTHONNOUSERSITE=1`: a pip-installed PyQt6 in `~/.local`
ships a newer Qt without the layer-shell plugin, which otherwise fails with
*"No shell integration named layer-shell found"*. The shell integration
(`QT_WAYLAND_SHELL_INTEGRATION=layer-shell`) is requested by `src/main.py` only on
compositors that have it, never on GNOME. `kasual.sh` also removes the
virtualenv's `bin` from `PATH`, so apps and games started from a source checkout
run with the system Python.

Options:

- `--provisioning`: removes the first-run marker and shows the app list again,
  then the notification about running in the background if no gamepad is on.
- `--version`: prints the version and exits.
- `show` / `hide`: brings up or minimizes the Desktop of the Kasual Desktop that is
  already running, the same as Show in the tray menu or Minimize
  Kasual Desktop in the Home menu.
- `show-menu` / `hide-menu` / `toggle-menu`: the same for its Home menu.
- `quit`: closes the running Kasual Desktop, the same as Quit in the tray menu.

Running from sources enables the test API automatically (`KD_TEST_API`), which
the behavioral suite talks to.

### Extensions

- `tools/reinstall_gnome_extension.sh`: installs the Kasual Helper extension from
  the repository for the current user.
- `tools/reinstall_firefox_extension.sh`: installs the `kasual-pad` Firefox
  extension and a native messaging host pointing at the repository.
- `tools/build_firefox_extension.sh`: packs the Firefox extension and its sources
  for signing, and prints where the files are and where to upload them.
- `tools/restore_packaged_extensions.sh`: removes those local copies so the
  packaged extensions load again.
- `tools/uninstall_gnome_extension.sh`: removes a locally installed Kasual Helper.
- `make firefox-extension`: copies the feedback sounds and generates
  `src/kasual_kit.js` for loading the Firefox extension during development. See
  [its README](../packaging/firefox-extension/kasual-pad@consoledesktop.org/README.md).

### Translations

`tools/update_translations.sh` extracts the strings from the code, refreshes the
`.ts` files in `locale/` and compiles them to `.qm` (`./tools/update_translations.sh en`
for one language only). It needs `pylupdate6` and `lrelease`.

## Windows

The Windows port runs the same shared UI as a desktop surface (no layer-shell;
that is Linux-only). To run it from source you need:

- **Windows 10 or 11.**
- **Python 3.11+** (3.12 recommended). Unlike Linux, Windows uses pip's PyQt6
  (there is no layer-shell version lock), installed into a virtual environment.
- **A controller** recognised by Windows. Input is read cooperatively via
  `pygame`/XInput, with no exclusive grab. This part is experimental.
- **(Optional, for the HUD)** RivaTuner Statistics Server, typically installed
  with MSI Afterburner. See [hud.md](hud.md).

```powershell
git clone https://github.com/thanek/kasual-desktop.git
cd kasual-desktop
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt -r requirements-windows.txt
.\kasual.ps1
```

`requirements-windows.txt` adds the Windows adapters' deps: `pywin32` (Win32
window/app/brightness), `comtypes` and `pycaw` (Core Audio volume and output devices), `psutil` (network /
process discovery), `screen_brightness_control` (built-in panel) and Microsoft's
`winrt-*` projection (Action Center notifications).
`packaging/windows/requirements.txt` pins the versions the installer ships.

`kasual.ps1` clears the Python bytecode cache and launches
`src\windows_main.py` with the venv's interpreter; it takes the same options as
`kasual.sh`. The commands for a running Kasual Desktop reach it over a named pipe.

### Installer

```powershell
.\tools\build_windows_installer.ps1
```

The script writes `build\dist\kasual-desktop-<version>-setup.exe`. It downloads
its own Python and Inno Setup into `build\windows`, so nothing has to be
installed first. The version comes from the git tag; `-Version` overrides it.

With `-Try` it also installs the result into a temporary folder, checks it and
uninstalls it, which needs a computer without Kasual Desktop installed. The release
workflow runs the same two steps, `build.ps1` and `try_installer.ps1` from
`packaging\windows`.

`.\tools\open_windows_sandbox.ps1` opens Windows Sandbox with `build\dist` on its
desktop, to try the installers by hand. Close it before building again: it locks
the files it shares.

## Configuration files

| | Linux | Windows |
|---|---|---|
| Config root | `~/.config/kasual-desktop` (or `$XDG_CONFIG_HOME`) | `%APPDATA%\kasual-desktop` |
| App tiles | `…/apps/*.desktop` | `…\apps\*.desktop` |
| Preferences | `…/preferences.json` | `…\preferences.json` |
| First-run marker | `…/.provisioned` | `…\.provisioned` |

`KD_CONFIG_DIR` points Kasual Desktop at another config root; the behavioral
suite uses it to run against a throwaway catalog.

Tiles of the bundled apps (`file_browser`, `web`) created by hand need an
**absolute** `Exec` path into the checkout (e.g.
`Exec=/home/you/kasual-desktop/apps/file_browser/file_browser.sh`); relative paths do not resolve
from `~/.config`.

## Building packages

All three formats are produced from a single descriptor (`nfpm.yaml`) by
[`nfpm`](https://nfpm.goreleaser.com/). The package version comes from the git
tag (e.g. `v0.2.0` → `0.2.0`), falling back to `pyproject.toml` when there is no
tag; the same value is baked into the app so it reports its own version at
runtime. The only build-time tools needed are `make`, `rsync` and `nfpm` (PyQt6
etc. are *runtime* deps, not required to build).

1. Install `nfpm`. On **Debian/Ubuntu** use the goreleaser apt repo:
   ```bash
   echo 'deb [trusted=yes] https://repo.goreleaser.com/apt/ /' \
     | sudo tee /etc/apt/sources.list.d/goreleaser.list
   sudo apt update && sudo apt install nfpm
   ```
   On **Arch**: `nfpm` is in the AUR (`yay -S nfpm-bin`). Any platform with Go:
   `go install github.com/goreleaser/nfpm/v2/cmd/nfpm@latest`. See the
   [nfpm install docs](https://nfpm.goreleaser.com/docs/install/) for other options.

2. Build:
   ```bash
   make deb      # -> build/dist/kasual-desktop_<version>_all.deb
   make rpm      # -> build/dist/kasual-desktop-<version>.noarch.rpm
   make arch     # -> build/dist/kasual-desktop-<version>-1-any.pkg.tar.zst
   make all      # all three
   make clean    # remove build/
   ```

   `make` first stages the runnable tree under `build/stage/` (what actually
   gets packaged, see `make stage`), including the GNOME and Cinnamon extensions, the Firefox
   extension and its native messaging host, then runs `nfpm` for each format.
   Output lands in `build/dist/`.

Publishing a GitHub Release triggers `.github/workflows/release.yml`, which runs
`make all` on a clean runner and attaches the resulting packages to the release.
