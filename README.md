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

<table align="center">
  <tr>
    <td align="center" width="33%">
      <a href="doc/screenshots/home-over-game.jpg"><img src="doc/screenshots/thumbs/home-over-game.jpg" width="280" alt="The Home menu over a running game with the MangoHud overlay" /></a>
      <br /><sub>Home menu over a game, MangoHud</sub>
    </td>
    <td align="center" width="33%">
      <a href="doc/screenshots/home-over-window.jpg"><img src="doc/screenshots/thumbs/home-over-window.jpg" width="280" alt="The Home menu over the GNOME desktop and an app in a window" /></a>
      <br /><sub>Home menu over your usual desktop</sub>
    </td>
    <td align="center" width="33%">
      <a href="doc/screenshots/apple-tv.jpg"><img src="doc/screenshots/thumbs/apple-tv.jpg" width="280" alt="Apple TV driven with a gamepad" /></a>
      <br /><sub>Apple TV on the gamepad</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <a href="doc/screenshots/glass-system.jpg"><img src="doc/screenshots/thumbs/glass-system.jpg" width="280" alt="Glass theme with the system wallpaper and a tile's actions menu" /></a>
      <br /><sub>Glass theme, tile actions</sub>
    </td>
    <td align="center" width="33%">
      <a href="doc/screenshots/glass-library.jpg"><img src="doc/screenshots/thumbs/glass-library.jpg" width="280" alt="Steam library on the main screen, light waves coloured from a picture" /></a>
      <br /><sub>Game library, wallpaper colours from a picture</sub>
    </td>
    <td align="center" width="33%">
      <a href="doc/screenshots/glass-config.jpg"><img src="doc/screenshots/thumbs/glass-config.jpg" width="280" alt="Configuration window open on Personalization" /></a>
      <br /><sub>Configuration: Personalization</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <a href="doc/screenshots/system-waves.jpg"><img src="doc/screenshots/thumbs/system-waves.jpg" width="280" alt="System theme at the large interface size, with the light waves animation and PlayStation button glyphs" /></a>
      <br /><sub>Large interface, PlayStation pad glyphs</sub>
    </td>
    <td align="center" width="33%">
      <a href="doc/screenshots/simple-drifting.jpg"><img src="doc/screenshots/thumbs/simple-drifting.jpg" width="280" alt="Simple theme at the compact interface size, without rounded corners, with the power menu open" /></a>
      <br /><sub>Compact interface, Simple theme</sub>
    </td>
    <td align="center" width="33%">
      <a href="doc/screenshots/glass-nebula.jpg"><img src="doc/screenshots/thumbs/glass-nebula.jpg" width="280" alt="Nebula animation, Outfit font and a library game's menu" /></a>
      <br /><sub>Nebula wallpaper, Outfit font</sub>
    </td>
  </tr>
</table>

<p align="center"><sub>Click a screenshot to see it full size.</sub></p>

## Features

- **Made for the gamepad.** You can do everything with the pad, and hints on the
  screen show the buttons of the one in your hand. A keyboard works too.
- **All your games in one place.** Your installed games from Steam, Heroic, Lutris
  (on Linux) and Epic Games (on Windows) appear on the main screen, below your
  favourite apps.
- **Home menu over games.** Switch apps, close a game, change the volume, read
  notifications or turn on the [performance overlay](doc/hud.md) without leaving
  the game.
- **Streaming and the web.** YouTube, Netflix, Prime Video, Apple TV, HBO Max,
  Canal+, Disney+ and any web page, all with the pad.
- **Made for the TV.** The interface fits any resolution, and you choose the screen
  and the speakers it uses.
- **Your look and sound.** Themes, animated wallpapers, fonts, effects and
  background music.
- **Runs on top of your desktop.** No separate session to log into; start it like
  any other app.

## Supported systems

| Desktop | Status | Notes |
|---|---|---|
| KDE Plasma 6 | Full | |
| GNOME 45+ | Full | |
| COSMIC | Full | |
| Sway, Hyprland | Full | |
| Cinnamon 6 | Full | Only in its Wayland session, which is not the default one. |
| Raspberry Pi OS | Full | See [Raspberry Pi OS](doc/raspberry-pi.md). |
| LXQt, other wlroots compositors | Partial | Switching windows may not work. |
| Windows 10 (1809+) / 11 | Experimental | 64-bit only. |

On Linux, Kasual Desktop needs a Wayland session. More about each desktop is in
[doc/compositors.md](doc/compositors.md).

**Gamepads:** Xbox, PlayStation, Nintendo Switch Pro, 8BitDo, Logitech and most
generic USB pads, wired or over Bluetooth.

## Installation

### Linux

Download the package for your distribution from
[GitHub Releases](https://github.com/thanek/kasual-desktop/releases) and install
it:

```bash
sudo apt install ./kasual-desktop_*_all.deb          # Debian 13+, Ubuntu 25.04+
sudo dnf install ./kasual-desktop-*.noarch.rpm        # Fedora, openSUSE
sudo pacman -U ./kasual-desktop-*-any.pkg.tar.zst     # Arch Linux
```

Then start **Kasual Desktop** from the application menu. On GNOME it first helps you
turn on the extension it needs.

### Windows (experimental)

Download `kasual-desktop-<version>-setup.exe` from
[GitHub Releases](https://github.com/thanek/kasual-desktop/releases) and run it. The
installer is not signed, so if Windows SmartScreen stops it, choose **More info**,
then **Run anyway**.

Then start **Kasual Desktop** from the Start menu. Until you turn on a gamepad, it
waits in the system tray.

To update, on either system, install the newer version over the old one; your tiles
and settings stay. To run the latest code instead, see
[doc/development.md](doc/development.md).

## First run

Kasual Desktop shows the apps it found, such as Steam, Heroic and the streaming
services, and you pick the ones you want as tiles. You can also have it start with
the system and notify you about new versions (it checks GitHub once a day).
All of this can be changed later.

Then press the **Home** button on the pad at any time, also over a game, to open the
Home menu. In Steam, hold it instead, as Steam uses a short press itself.

## Everyday use

### Tiles and libraries

- The **＋** tile adds an app or a game to your favourites.
- **Y** on a tile opens its actions: move, unpin, settings.
- An app you started elsewhere gets a tile while it runs; **Pin to menu** keeps it.
- Your game libraries are listed under the favourites. Choose which ones, and in what
  order, in **Configuration → Libraries**. Newly installed games show up on their own.

You can also [make a tile by hand](doc/tiles.md), for a script, an emulator or a web
page.

### Streaming and the web

The streaming tiles and the web browser use your installed Firefox (on Linux any
except a snap, which is Ubuntu's default). Each tile keeps its own logins, separate
from your everyday Firefox. If you have no Firefox, the Windows installer can add it.

> **Note:** The streaming tiles are not official apps. They open the services' public
> websites, so they may look and behave differently from the official apps. Kasual
> Desktop is not affiliated with, endorsed by or supported by Netflix, Amazon,
> Apple, HBO, Canal+, Disney or Google; all names and trademarks belong to their
> respective owners. Please report problems with these tiles to
> [Kasual Desktop](https://github.com/thanek/kasual-desktop/issues), not to the
> services.

### Making it yours

The **Configuration** menu lets you choose, among others:

- the **screen** and the **size** of the interface,
- the **audio output**, used only while a gamepad is connected, so your system's own
  sound settings stay as they are,
- the **theme, wallpaper, fonts and effects** (see [doc/themes.md](doc/themes.md)),
- the **background music**,
- the **shortcut that opens the Home menu**, if your pad has no Home button or a game
  needs it.

Shortcuts, keyboard keys and commands for scripts are described in
[doc/controls.md](doc/controls.md).

## Troubleshooting

- **Kasual Desktop opens a setup card instead of the desktop.** It lists what is
  missing (gamepad access, the GNOME extension, layer-shell support) with
  commands that fix it. The gamepad access card closes by itself as soon as
  access is there.
- **`apt` refuses to install Kasual Desktop because of `layer-shell-qt`.** The
  package needs Debian 13, Ubuntu 25.04 or newer, or a distribution based on
  them.
- **No performance overlay option over a game.** The **MangoHud** tab in the
  Configuration menu checks your setup and tells you what to do; more in
  [doc/hud.md](doc/hud.md).

## Documentation

- [Controls](doc/controls.md): the Home menu shortcut, the web browser, the keyboard,
  commands
- [Making your own tiles](doc/tiles.md)
- [Themes and appearance](doc/themes.md)
- [Performance overlay](doc/hud.md)
- [Desktops in detail](doc/compositors.md) and [Raspberry Pi OS](doc/raspberry-pi.md)
- For developers: [development](doc/development.md),
  [architecture](doc/architecture.md), [testing](doc/testing.md)

## License

Kasual Desktop is free software licensed under the **GNU General Public License
v3.0 or later**. See [LICENSE](LICENSE) for details.

The bundled fonts and background music keep their own licenses, described next to
the files in [assets/fonts/](assets/fonts/README.md#licenses) and
[assets/sounds/](assets/sounds/README.md).

## Credits

Interface sounds synthesized for Kasual Desktop by the generators in
[tools/sound/](tools/sound/), plus one by **HaelDB**, all released under CC0.

Background music by **Kevin MacLeod** ([incompetech.com](https://incompetech.com)),
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and by
**The Cynic Project** ([cynicmusic.com](https://cynicmusic.com)), released under CC0.
"The Long Pause" and "Low Light Protocol" were generated with AI (Google Lyria 3.5). See
[assets/sounds/](assets/sounds/README.md) for the list of tracks and the changes
made to them.

## AI notice

This project was developed with the assistance of AI.
