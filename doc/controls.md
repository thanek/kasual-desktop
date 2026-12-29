# Controls

The hint bar at the bottom of the screen shows what the buttons do at the moment.
This page covers what does not fit there.

## The Home menu shortcut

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

## The Firefox tile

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

## Keyboard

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

## Commands

`kasual-desktop show` and `kasual-desktop hide` bring up or minimize an already
running Kasual Desktop, e.g. from a keyboard shortcut. Starting Kasual Desktop again
while it runs, e.g. from its icon, brings it up too.

`kasual-desktop show-menu`, `hide-menu` and `toggle-menu` do the same for the
Home menu, also over a running application. Bind `kasual-desktop toggle-menu` to
a global shortcut in your desktop environment to get a Home button on the
keyboard. A menu opened this way takes the keyboard, so the arrow keys, Enter and
Escape drive it at once, and closing it gives the keyboard back to the application.

`kasual-desktop --provisioning` starts Kasual Desktop with the list of apps from the
first run. Quit a running one first.

`kasual-desktop quit` closes Kasual Desktop, like Quit in the tray menu.

On Linux the same commands are available on the session bus as `Show`, `Hide`, `ShowMenu`,
`HideMenu`, `ToggleMenu` and `Quit`:

```sh
busctl --user call org.consoledesktop.KasualDesktop /Desktop \
    org.consoledesktop.KasualDesktop.Desktop1 ToggleMenu
```

On Windows `kasual-desktop` is not on the `PATH`, so give its full path, with any of
the commands above:

```powershell
& "$env:LOCALAPPDATA\Programs\Kasual Desktop\kasual-desktop.cmd" toggle-menu
```
