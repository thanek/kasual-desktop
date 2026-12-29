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

- **Gamepad first.** Every screen is driven with the pad, and hint bars show
  the buttons of the pad in your hand. A keyboard works too (see
  [Using a keyboard](#using-a-keyboard)).
- **Tile bar for games and apps.** Steam, Heroic, Lutris, single games, any
  application. Pinned tiles stay, running windows get their own tiles, and an
  animated light on a tile tells you the app is running.
- **All your games on the main screen.** Below your favourites, Kasual Desktop
  lists the games installed in Steam, Heroic and Lutris (on Windows: Steam,
  Heroic and Epic Games), with their covers, so
  you can start any of them without opening the launcher first (see
  [Libraries](#libraries)).
- **Made for the TV.** The interface scales so that a tile always takes the same
  part of the screen, whatever the resolution, and adjusts itself when you switch
  the TV to a different mode (see
  [Screen and interface size](#screen-and-interface-size)).
- **Home menu over games.** Switch apps, close a game, change volume and
  brightness, read notifications, and set the in-game performance overlay
  ([HUD](doc/hud.md)) without leaving the game.
- **Your screen and your speakers.** Choose the monitor Kasual Desktop runs on,
  and the apps and games you launch open there too. Also choose the audio
  output it plays through, e.g. the TV instead of the desk speakers,
  without changing your desktop's own sound settings (see
  [Audio output](#audio-output)).
- **Your look and sound.** Choose the theme, the wallpaper (including animated
  ones and your own videos), background music, fonts and interface effects, all
  from the pad (see [Personalization](#personalization)).
- **Steam the way you like it.** The Steam tile opens Big Picture, and switches
  a Steam that is already running on the desktop to Big Picture too.
- **Streaming and the web.** YouTube, Netflix, Prime Video, Apple TV, HBO Max,
  Canal+ and any other web page, driven with the pad in your installed Firefox (see
  [Streaming and the web](#streaming-and-the-web)).
- **Bundled apps.** File Browser, made for the pad.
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
| Cinnamon 6 | Full | In its Wayland session only, which is not the default one. |
| Raspberry Pi OS (labwc) | Full | See [Raspberry Pi OS](doc/raspberry-pi.md). Older releases on wayfire are untested. |
| LXQt, other wlroots compositors | Partial | Window switching only where the compositor offers it. |
| Windows 10 (1809+) / 11 | Experimental | 64-bit only. |

On Linux, Kasual Desktop needs a Wayland session; X11 sessions are not supported,
and there Kasual Desktop only shows a message saying so.
Technical details for each desktop are in [doc/compositors.md](doc/compositors.md).

## Supported gamepads

Kasual Desktop recognises the pad by its buttons' positions, so the same button
does the same thing on every pad, and hint bars show the glyphs printed on it:

- **Xbox and Xbox-style pads**, wired or over Bluetooth (including 8BitDo in
  X-input mode),
- **PlayStation** (DualShock, DualSense),
- **Nintendo** (Switch Pro Controller and compatible),
- **DirectInput pads**: Logitech pads in D mode, 8BitDo pads in D-input mode
  and licensed DirectInput pads,
- **generic USB pads**.

On Linux Kasual Desktop takes the pad over while it is in charge and passes it
on to the games it launches. Games see your controller under its own name and
can make it rumble. On Windows the pad handling is **experimental**.

In long lists, the **right stick** scrolls quickly through the page.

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

Then start **Kasual Desktop** from the application menu, or run
`kasual-desktop`. The package pulls in all dependencies and grants your user
access to the gamepad, so there is nothing more to configure.

**On GNOME** Kasual Desktop works together with the Kasual Helper extension,
which the package installs for you. On first launch Kasual Desktop walks you
through turning it on.

**On Cinnamon** pick the Wayland session on the login screen. Kasual Desktop
turns its extension on by itself.

To run the latest code from the repository instead, see
[doc/development.md](doc/development.md).

### Windows (experimental)

Download `kasual-desktop-<version>-setup.exe` from
[GitHub Releases](https://github.com/thanek/kasual-desktop/releases) and run it.
It needs no administrator rights and brings everything Kasual Desktop runs on,
which takes about 600 MB on disk.

The installer is not signed, so Windows SmartScreen may say that it protected your
PC. Choose **More info**, then **Run anyway**.

The YouTube, Netflix, Prime Video, Apple TV, HBO Max, Canal+ and web tiles need
Firefox. If you do not have it, the installer can download and install it for you.

Then start **Kasual Desktop** from the Start menu. Without a gamepad turned on it
waits in the system tray.

To update, run the installer of the newer version: it closes a running Kasual
Desktop, together with its File Browser and web tiles, and keeps your
tiles and settings. To uninstall, use **Settings → Apps**; the uninstaller asks
whether to delete your tiles and settings too.

To run the latest code from the repository instead, see
[doc/development.md](doc/development.md#windows).

## First run

On first launch Kasual Desktop offers a list of apps to put on the tile bar:

- **Linux**: File Browser, plus Steam and Heroic when installed,
  and YouTube, Netflix, Prime Video, Apple TV, HBO Max, Canal+ and Firefox when
  your Firefox can [take the pad](#streaming-and-the-web).
- **Windows**: File Browser, plus Steam and Heroic when installed, and YouTube,
  Netflix, Prime Video, Apple TV, HBO Max, Canal+ and Firefox when Firefox is installed.
  Steam opens in Big Picture and Heroic in full screen.

There you can also choose to start Kasual Desktop at system startup; the option
is available later under Configuration → System too, next to the settings of the
clock: 24-hour time, seconds, the date and the day of the week.

The second switch there is **Notify about new versions**, on unless you turn it
off. Once a day Kasual Desktop then asks GitHub for the number of the latest
release, sending nothing about you or your computer beyond what every web request
carries, such as your IP address. A newer release shows up once in the
notifications and stays visible under Configuration → System, where **Check now**
looks at once. Kasual Desktop only tells you about it; installing it is up to you.
A copy run from sources never looks by itself.

To see the list again, quit Kasual Desktop and run `kasual-desktop --provisioning`.

On Windows `kasual-desktop` is not on the `PATH`, so give its full path, here and
in the commands below:

```powershell
& "$env:LOCALAPPDATA\Programs\Kasual Desktop\kasual-desktop.cmd" --provisioning
```

`kasual-desktop show` and `kasual-desktop hide` bring up or minimize an already
running Kasual Desktop, e.g. from a keyboard shortcut. Starting Kasual Desktop again
while it runs, e.g. from its icon, brings it up too.

`kasual-desktop show-menu`, `hide-menu` and `toggle-menu` do the same for the
Home menu, also over a running application. Bind `kasual-desktop toggle-menu` to
a global shortcut in your desktop environment to get a Home button on the
keyboard. A menu opened this way takes the keyboard, so the arrow keys, Enter and
Escape drive it at once, and closing it gives the keyboard back to the application.

`kasual-desktop quit` closes Kasual Desktop, like Quit in the tray menu.

On Linux the same commands are available on the session bus as `Show`, `Hide`, `ShowMenu`,
`HideMenu`, `ToggleMenu` and `Quit`:

```sh
busctl --user call org.consoledesktop.KasualDesktop /Desktop \
    org.consoledesktop.KasualDesktop.Desktop1 ToggleMenu
```

## Adding your own tiles

### From the pad

- The **＋** tile at the end of the bar lists installed apps that are not on the
  bar yet.
- A running app that has no tile gets a temporary one; **Pin to menu** in its
  actions (Y) keeps it.
- The actions of a pinned tile (Y) let you **Move** it, **Unpin** it, or open its
  **Settings**: the tile colour, and the shortcut that opens the Home menu over
  this app, when it should differ from the global one.

### The Home menu shortcut

**Configuration → System** sets which shortcut opens the Home menu: pressing or
holding Home, pressing or holding SELECT + START, or holding START or SELECT
alone, or **Own shortcut…**, which records one from the pad. Only that one works,
on Kasual Desktop's own screens too; over an app the others are left to the app.
Without a pad button for it, the menu opens with the mouse or the keyboard. On
Windows an app also sees the buttons of the chosen shortcut.

An own shortcut is START, SELECT, X, L3 or R3 held alone, or up to three buttons
pressed or held together. A, B and Y cannot be used, as they drive Kasual Desktop;
LB, RB and one D-pad direction can, together with another button. A D-pad
direction always reaches the app as well. The triggers, the sticks and the extra
buttons of some pads are not recorded.

The hint bar draws the shortcut that works at the moment; an hourglass next to it
means holding it.

Two narrower settings go before the global one:

1. a tile's own, in its **Settings**;
2. its library's, for a game or a recommended app: **Configuration → Libraries**,
   Y on the library.

Steam answers a press of Home itself, so while the global shortcut is a press of
Home, the Steam tile and the Steam library use holding Home instead, unless you
pick another one for them.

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
X-Kasual-RecallMenuTrigger=HOME_HOLD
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
| `X-Kasual-RecallMenuTrigger` | The shortcut that opens the Home menu over this app: `HOME_PRESS`, `HOME_HOLD`, `SELECT_START_PRESS`, `SELECT_START_HOLD`, `START_HOLD` or `SELECT_HOLD` (held for a second). `GLOBAL`: always the global setting. `GLOBAL_LEAVING_HOME`: the global setting, except that a press of Home becomes holding it. Without the key a game or a recommended app follows its library's setting, and any other tile the global one. |
| `X-Kasual-MinimizeOnLaunch` | `true`: Kasual Desktop minimizes its home screen when the app starts in a window, so your desktop environment's own desktop shows around it. By default the home screen stays behind the window. Set from the tile's settings. |
| `X-Kasual-Order` | Position on the bar; lower goes first. |
| `X-Kasual-Env` | Extra environment variables, `KEY=value;KEY2=value2`. |
| `X-Kasual-HideGraceMs` | How long Kasual Desktop stays on screen after launching, in milliseconds (default `0`). |

Kasual Desktop reads the folder at startup, so restart it after adding a file.

## Libraries

Below the tile bar, Kasual Desktop shows a section called **Recommended apps**:
the same apps the [first run](#first-run) offers, ready to start whether or not
they are on the tile bar. Next comes a
section for each game launcher it finds: **Steam**, **Heroic** and **Lutris** on
Linux, **Steam**, **Heroic** and **Epic Games** on Windows. Every installed game gets a tile with its cover (games
from Epic Games get the launcher's icon); pick it to start the game through its
launcher. A favourite tile that comes from a library carries the library's badge.

In **Configuration → Libraries** you choose which libraries appear on the main
screen, in what order, and whether the games' names are shown under their covers.
The **[＋]** tile lists the same libraries in the same order, hidden ones included.

## Streaming and the web

The YouTube, Netflix, Prime Video, Apple TV, HBO Max, Canal+ and Firefox tiles open
your installed Firefox in full screen, with an extension that lets the pad drive the
pages. Each tile has its own profile, so its logins and settings are separate from
the other tiles and from your everyday Firefox.

On Windows any Firefox will do, from the Microsoft Store or from Mozilla. On Linux
any Firefox will do except a snap (Ubuntu's default): with a snap Kasual Desktop
does not offer them.

> **Note:** The Netflix, Prime Video, Apple TV, HBO Max, Canal+ and YouTube tiles are not
> official apps of these services. They open the services' public websites, so they may
> look and behave differently from the apps released by the brands' owners. Kasual
> Desktop is not affiliated with, endorsed by or supported by Netflix, Amazon,
> Apple, HBO, Canal+ or Google; all names and trademarks belong to their respective owners.
> Please report problems with these tiles to
> [Kasual Desktop](https://github.com/thanek/kasual-desktop/issues), not to the
> services.

The **Firefox** tile is a web browser. It starts on your bookmarks:

| Pad | Does |
|---|---|
| D-pad / left stick | Move between links, buttons and fields |
| A | Select; on a text field, open the on-screen keyboard |
| B | Close what is open |
| X | Address bar and search |
| LB / RB | Back / forward |
| LT / RT | Previous / next section of the page |
| Right stick | Scroll; with the left stick held down, zoom |
| Start | Browser bar: reload, home, bookmarks |

Any video in full screen gets player controls: A plays and pauses, left and right
seek, LT / RT change the volume, Y skips an intro where the player offers it.

To give a site of your own its own tile, [create one by hand](#by-hand) with this
`Exec`:

```ini
Exec=/usr/share/kasual-desktop/apps/web/web.sh https://example.com
```

On Windows run the script with Kasual Desktop's own Python, with your user name in
place of `you`:

```ini
Exec="C:\\Users\\you\\AppData\\Local\\Programs\\Kasual Desktop\\python\\pythonw.exe" "C:\\Users\\you\\AppData\\Local\\Programs\\Kasual Desktop\\apps\\web\\web.py" https://example.com
```

## Screen and interface size

**Configuration → Screen** picks the screen Kasual Desktop runs on and the
**Interface size**. Kasual Desktop scales itself to the screen's resolution, so
a highlighted tile always takes the same part of its height:

- **Large**: a third of the screen.
- **Standard** (the default): a quarter.
- **Compact**: a fifth.

The bundled File Browser follows the chosen size; other apps do not.

Choosing a size restarts Kasual Desktop at once and brings you back to the
settings. If you set Qt's own scaling
(`QT_SCALE_FACTOR`, `QT_SCREEN_SCALE_FACTORS` or `QT_ENABLE_HIGHDPI_SCALING`),
Kasual Desktop keeps to it and does not offer the sizes. The display scale set in
Windows changes nothing here: Kasual Desktop goes by the resolution alone.

## Personalization

**Configuration → Personalization** sets how Kasual Desktop looks and sounds:

- **Theme**: Simple (the default, Kasual Desktop's own flat look), Glass
  (translucent panes; real glass where the desktop can blur behind it, frosted
  where it can't) or System (your desktop's own colours). See
  [doc/themes.md](doc/themes.md) for what each desktop gives them.
- **Accent colour** and **Rounded corners**.
- **Fonts** for the interface (Plus Jakarta Sans by default, also Inter and
  Outfit).
- **Interface effect**: how the focused button reacts, Smooth (the default) or
  Gel, or no effect.
- **Wallpaper**: your desktop's wallpaper (the default), a picture of your own, a
  video of your own (looped and silent, paused while an app or a game is in
  front), or an animation: drifting lights, light waves or nebula. An animation
  takes its colours from a palette, from the system wallpaper or from a picture
  you pick, and has sliders for its speed and look.

The wallpaper, the interface effect and the font change at once. The theme, the
accent colour and the corners restart Kasual Desktop, which then brings you back
to the settings.

**Background sound**, in the **Sound** tab under the audio output, plays music
quietly while you browse the desktop: one of the bundled tracks or a sound file
of your own. It fades in gently and stays on when you switch the audio output.

## Using a keyboard

Every screen also works with the keyboard; the hint bars then show keys instead
of pad buttons.

| Key | Does |
|---|---|
| Arrows | Move |
| Enter | Select |
| Esc | Back |
| Space | Flips the switch in focus; elsewhere Actions (like Y on the pad) |
| `[` / `]` | Previous / next section |
| `-` / `=` | Volume down / up |
| Page Up / Page Down | Scroll |

In Firefox, Q stands for X and the Menu key for Start as well.

## Audio output

The **Audio output** setting in the Configuration menu picks the device Kasual
Desktop plays through while a controller is connected, for example the TV
instead of the desk speakers. When the controller goes away or Kasual Desktop
quits, the previous output comes back. Your system's own sound settings are
never changed: with **Chosen by the system** (the default) Kasual Desktop does
not touch the sound at all.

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

More in [doc/](doc/): the performance overlay, [themes](doc/themes.md),
Raspberry Pi OS, details for each desktop, and documentation for developers.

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
