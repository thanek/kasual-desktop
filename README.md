<div align="center">
  <img src="assets/icons/hicolor/128x128/apps/kasual-desktop.png" alt="Kasual Desktop - icon" />
  <h1>Kasual Desktop</h1>
</div>

Kasual Desktop turns your PC into a console-like living room machine. You pick
games and apps from a tile bar with a gamepad, and a Home menu on the gamepad's
Home button comes up over anything you launched, fullscreen games included.
No keyboard or mouse needed.

<div align="center">
  <a href="https://youtu.be/0NrV0Tr0HXA">
    <img src="https://img.youtube.com/vi/0NrV0Tr0HXA/hqdefault.jpg" alt="Kasual Desktop - video"/>
  </a>
  <p>Click the thumbnail above to watch the video on YouTube.</p>
</div>

## Features

- **Gamepad first.** Every screen is driven with the pad, and hint bars show
  the buttons of the pad in your hand.
- **Tile bar for games and apps.** Steam, Heroic, Lutris, single games, any
  application. Pinned tiles stay, running windows get their own tiles.
- **Home menu over games.** Switch apps, close a game, change volume and
  brightness, read notifications, and set the in-game performance overlay
  ([HUD](doc/hud.md)) without leaving the game.
- **Your screen and your speakers.** Choose the monitor Kasual Desktop runs on,
  and the apps and games you launch open there too. On Linux, also choose the
  audio output it plays through, e.g. the TV instead of the desk speakers,
  without changing your desktop's own sound settings (see
  [Audio output](#audio-output-linux)).
- **Your look.** Choose the theme (Simple, Glass, or System, which follows
  your desktop's look), the accent colour and how rounded the corners are, all
  from the pad on Linux. Glass is real glass where the desktop can blur behind
  it and frosted where it can't; see [doc/themes.md](doc/themes.md) for the
  themes and what each desktop gives them.
- **Bundled apps.** File Browser, YouTube and Netflix (proof of concept, through
  a Firefox kiosk window), all made for the pad.
- **Stays out of your way.** The mouse pointer hides while the pad is in use,
  notification banners don't get stuck on screen, and the screen doesn't blank
  mid-session.
- **Runs on top of your existing desktop.** No separate session to log into;
  start it from the application menu or at system startup.

## Supported desktops

| Desktop | Status | Notes |
|---|---|---|
| KDE Plasma 6 | Full | |
| GNOME 45+ | Full | Uses the bundled Kasual Helper extension; Kasual Desktop helps you turn it on. |
| Sway | Full | |
| Hyprland | Full | |
| COSMIC | Full | |
| Raspberry Pi OS (labwc, wayfire) | Untested on hardware | See [Raspberry Pi OS](doc/raspberry-pi.md). |
| LXQt, other wlroots compositors | Partial | Window switching only where the compositor offers it. |
| Windows 10 / 11 | Experimental | Run from source, no installer yet. |

On Linux, Kasual Desktop needs a Wayland session; X11 sessions are not supported.
Technical details for each desktop are in [doc/compositors.md](doc/compositors.md).

## Supported gamepads

Kasual Desktop recognises the pad by its buttons' positions, so the same button
does the same thing on every pad, and hint bars show the glyphs printed on it:

- **Xbox and Xbox-style pads** (including 8BitDo in X-input mode),
- **PlayStation** (DualShock, DualSense),
- **Nintendo** (Switch Pro Controller and compatible),
- **generic USB pads**.

On Linux Kasual Desktop takes the pad over while it is in charge and passes it
on to the games it launches (Steam and others see an ordinary controller). On
Windows the pad handling is **experimental**.

## Installation

### Linux

Download the package for your distribution from
[GitHub Releases](https://github.com/thanek/kasual-desktop/releases) and install
it:

```bash
sudo apt install ./kasual-desktop_*_all.deb          # Debian, Ubuntu
sudo dnf install ./kasual-desktop-*.noarch.rpm        # Fedora, openSUSE
sudo pacman -U ./kasual-desktop-*-any.pkg.tar.zst     # Arch Linux
```

Then start **Kasual Desktop** from the application menu, or run
`kasual-desktop`. The package pulls in all dependencies and grants your user
access to the gamepad, so there is nothing more to configure.

**On GNOME** Kasual Desktop works together with the Kasual Helper extension,
which the package installs for you. On first launch Kasual Desktop walks you
through turning it on.

To run the latest code from the repository instead, see
[doc/development.md](doc/development.md).

### Windows (experimental)

There is no installer yet; Kasual Desktop runs from source. You need Python 3.11+
(3.12 recommended) and a controller recognised by Windows.

```powershell
git clone https://github.com/thanek/kasual-desktop.git
cd kasual-desktop
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt -r requirements-windows.txt
.\kasual.ps1
```

## First run

On first launch Kasual Desktop offers a list of apps to put on the tile bar:

- **Linux**: File Browser and YouTube, plus Steam, Heroic and Netflix when
  Steam, Heroic or Firefox is installed.
- **Windows**: apps found in the Start Menu.

There you can also choose to start Kasual Desktop at system startup; the option
is available later in the Configuration menu too.

To see the list again, run `kasual-desktop --provisioning` (`.\kasual.ps1
--provisioning` on Windows).

On Linux, `kasual-desktop show` and `kasual-desktop hide` bring up or minimize an
already running Kasual Desktop, e.g. from a keyboard shortcut.

## Adding your own tiles

### From the pad

- The **＋** tile at the end of the bar lists installed apps that are not on the
  bar yet.
- A running app that has no tile gets a temporary one; **Pin to menu** in its
  actions (Y) keeps it.
- The actions of a pinned tile (Y) let you **Move** it, **Unpin** it, or open its
  **Settings**: the tile colour, and whether the Home menu opens on pressing or
  on holding the Home button (holding is handy for games that use Home
  themselves, such as Steam Big Picture).

### By hand

For anything the list does not offer (a Steam game, an emulator, a script),
create a `.desktop` file in the tiles folder:

- Linux: `~/.config/kasual-desktop/apps/`
- Windows: `%APPDATA%\kasual-desktop\apps\`

For example, `~/.config/kasual-desktop/apps/witcher3.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=The Witcher 3
Exec=steam steam://rungameid/292030
Categories=Game
X-Kasual-Icon=fa5s.dragon
X-Kasual-Color=#8b0000
X-Kasual-RecallMenuTrigger=BTN_MODE_HOLD_1S
X-Kasual-Order=20
```

| Key | Meaning |
|---|---|
| `Name` | Tile label (required). |
| `Exec` | Command and arguments (required). On Windows usually the path to a `.lnk` or `.exe`. |
| `Categories` | Include `Game` for games: it enables the [performance overlay](doc/hud.md) for them. |
| `Icon` | System icon name, used when `X-Kasual-Icon` is not given. |
| `X-Kasual-Icon` | A [QtAwesome](https://github.com/spyder-ide/qtawesome) icon name, e.g. `fa5s.gamepad`, `fa5b.steam`. |
| `X-Kasual-Color` | Tile colour (default `#2e3440`). |
| `X-Kasual-RecallMenuTrigger` | `BTN_MODE_CLICK` (default): Home opens the menu on press; `BTN_MODE_HOLD_1S`: on holding Home for a second. |
| `X-Kasual-Order` | Position on the bar; lower goes first. |
| `X-Kasual-Env` | Extra environment variables, `KEY=value;KEY2=value2`. |
| `X-Kasual-HideGraceMs` | How long Kasual Desktop stays on screen after launching, in milliseconds (default `0`). |

Kasual Desktop reads the folder at startup, so restart it after adding a file.

## Audio output (Linux)

The **Audio output** setting in the Configuration menu picks the device Kasual
Desktop plays through while a controller is connected, for example the TV
instead of the desk speakers. When the controller goes away or Kasual Desktop
quits, the previous output comes back. Your system's own sound settings are
never changed: with **Chosen by the system** (the default) Kasual Desktop does
not touch the sound at all.

## Troubleshooting

- **Kasual Desktop opens a setup card instead of the desktop.** It lists what is
  missing (gamepad access, the GNOME extension, layer-shell support) with
  commands that fix it.
- **The windows are scattered on Ubuntu 24.04, Debian 12, Pop!_OS 24.04 or Linux
  Mint 22.** Releases still on Plasma 5 ship LayerShellQt for Qt 5 only, and
  Kasual Desktop needs the Qt 6 build. See
  [doc/development.md](doc/development.md#layershellqt-on-debian-and-ubuntu).
- **No performance overlay option over a game.** See [doc/hud.md](doc/hud.md).

## Documentation

More in [doc/](doc/README.md): the performance overlay, [themes](doc/themes.md),
Raspberry Pi OS, details for each desktop, and documentation for developers.

## License

Kasual Desktop is free software licensed under the **GNU General Public License
v3.0 or later**. See [LICENSE](LICENSE) for details.

The bundled fonts and background music keep their own licenses, described next to
the files in [assets/fonts/](assets/fonts/README.md#licenses) and
[assets/sounds/](assets/sounds/README.md).

## Credits

Interface sounds synthesized for Kasual Desktop, plus one by **HaelDB**, all released
under CC0.

Background music by **Kevin MacLeod** ([incompetech.com](https://incompetech.com)),
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and by
**The Cynic Project** ([cynicmusic.com](https://cynicmusic.com)), released under CC0.
"The Long Pause" and "Low Light Protocol" were generated with AI (Google Lyria 3.5). See
[assets/sounds/](assets/sounds/README.md) for the list of tracks and the changes
made to them.

## AI notice

This project was developed with the assistance of AI.
