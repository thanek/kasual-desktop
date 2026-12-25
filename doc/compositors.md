# Desktops in detail

Kasual Desktop needs a Wayland compositor that can stack its UI above fullscreen
applications, either through `wlr-layer-shell`, or through the bundled GNOME
Shell extension. Cinnamon runs on Wayland only in its Wayland session
(`cinnamon-wayland`); its default X11 session is not supported. The backend is picked automatically from the session. Window
management, overlay stacking, wallpaper, pointer hiding and notification popups
are the DE-specific pieces; everything else (audio, network, brightness,
gamepad, HUD) is DE-independent.

| Compositor | Status | Window management | Wallpaper | Notes |
|---|---|---|---|---|
| **KDE Plasma 6 (KWin)** | Full | KWin D-Bus scripts | Plasma config, else Plasma's default wallpaper package | The original target. |
| **Sway** | Full | `swaymsg` (i3-IPC) | `output … bg` from the Sway config | Minimize is emulated by moving windows to the scratchpad. Kasual Desktop takes the keyboard exclusively while it is in front. |
| **Hyprland** | Full | `hyprctl` | swww, hyprpaper, or HyDE's current-wallpaper file, whichever answers first | Minimize is emulated via a dedicated special workspace. Hyprland 0.57+ is driven with its Lua dispatch syntax. |
| **COSMIC (cosmic-comp)** | Full | `ext-foreign-toplevel-list` + `cosmic-toplevel-info`/`-management` (Wayland) | cosmic-config `com.system76.CosmicBackground` (slideshow directories understood) | The only backend with a real minimize. No IPC CLI, and no fullscreen among the compositor's management requests: a game that takes the screen without asking for fullscreen (Proton does) is given it over X11, as are its PIDs, which no toplevel protocol carries. No pointer hiding yet. |
| **GNOME 45+ (Mutter)** | Full | Kasual Helper extension (D-Bus) | `gsettings` background (dark variant and slideshow XML understood) | Requires the [Kasual Helper extension](#gnome-the-kasual-helper-extension); Mutter has no `wlr-layer-shell`. |
| **Cinnamon 6 (Muffin, Wayland session)** | Full | Kasual Helper Cinnamon extension (D-Bus) | `gsettings` `org.cinnamon.desktop.background` | Kasual Desktop enables the [extension](#cinnamon-the-kasual-helper-extension) itself. Muffin never gives a surface the layer-shell role twice, so Kasual Desktop's surfaces stay mapped and are parked off-screen instead of hidden. No web tiles on Linux Mint, whose Firefox is Mozilla's own build and loads no unsigned extension. |
| **labwc**, **wayfire** (Raspberry Pi OS) | labwc: Full; wayfire: untested on hardware | `wlr-foreign-toplevel-management` | pcmanfm's desktop profile, else `<config>/wallpaper` | Neither has an IPC CLI, so Kasual Desktop speaks the protocol itself. See [raspberry-pi.md](raspberry-pi.md). |
| **LXQt** | Partial | `wlr-foreign-toplevel-management`, where the session's compositor offers it | pcmanfm-qt's desktop profile, else `<config>/wallpaper` | Tested on LXQt Wayland (Miriway). |
| Other wlroots (e.g. river) | Partial | `wlr-foreign-toplevel-management`, where offered | pcmanfm/pcmanfm-qt's desktop profile, else `<config>/wallpaper` static file | Falls back to no window switching if the compositor does not offer the protocol. |

The backends are exercised end-to-end on live sessions by the
[behavioral suite](../tests/behavioral/README.md), including launching real games
and reaching a launcher that maps behind Steam's Big Picture. KDE, GNOME, Hyprland,
Sway, COSMIC and Cinnamon have each been run through it in full. See [testing.md](testing.md).

## Wallpaper

Whenever a compositor's own wallpaper source comes up empty, Kasual Desktop falls
back to a static image at `<config>/wallpaper` (a file or a symlink into your own
collection), and finally to the Desktop's built-in background. The wallpaper is
resolved on every launch, so a restart picks up a change.

## Hiding the idle pointer

While a gamepad drives, the mouse pointer is hidden over Kasual Desktop and over
the apps it launched:

- **GNOME**: by the Kasual Helper extension. Over X11 windows the pointer stays,
  because hiding it there takes keyboard focus away from Steam Big Picture.
- **KDE**: through KWin's hide-cursor effect.
- **Sway**: `seat hide_cursor`.
- **Hyprland**: the `cursor:inactive_timeout` setting.
- **Cinnamon**: by its Kasual Helper extension.

## Notification popups

GNOME and KDE hide a notification banner only after they see keyboard or mouse
input, so with only a gamepad in use banners would stay on screen. While a
gamepad drives, Kasual Desktop lets ordinary banners expire on their own, and
dismisses the critical ones when its Notifications menu is opened:

- **GNOME**: by the Kasual Helper extension; all notifications remain in GNOME's
  own notification list.
- **KDE**: closing a notification also removes it from Plasma's notification
  history.
- **wlroots** (mako, dunst, swaync): ordinary banners close after 5 seconds.

## GNOME: the Kasual Helper extension

Mutter implements neither `wlr-layer-shell` nor any window-list protocol for
clients, so on GNOME both jobs are done by a small Shell extension that Kasual
Desktop talks to over D-Bus (`org.consoledesktop.GnomeHelper`). It reports the
windows with their PIDs, activates/minimizes/closes them, and keeps Kasual
Desktop's frameless surfaces stacked above a fullscreen game, including
suppressing Mutter's direct scanout, which would otherwise hide any overlay drawn
over the game. It also hides the idle pointer and lets notification banners
expire (see above).

`./install.sh` installs it for the current user; the packages ship it system-wide.
Either way it lands on disk after the running GNOME Shell built its extension
list, and Wayland offers no way to reload the Shell, so **log out and back in
first**, then enable it once per user:

```bash
gnome-extensions enable kasual-helper@consoledesktop.org
```

Until that re-login, `gnome-extensions` reports the extension does not exist.

A copy in `~/.local/share/gnome-shell/extensions/` takes precedence over the
packaged one in `/usr/share`. `tools/restore_packaged_extensions.sh` removes the
local copies so the packaged ones load again, and
`tools/uninstall_gnome_extension.sh` removes a locally installed one.

Because window management depends on it, Kasual Desktop checks the extension on
GNOME **before starting anything else**. If it is installed but disabled, a dialog
offers to enable it right there. If it is on disk but this session never loaded
it, the dialog offers **Log out**. If it is missing outright, the dialog shows the
command above and waits for a **Retry**.

## Cinnamon: the Kasual Helper extension

Muffin implements `wlr-layer-shell`, so Kasual Desktop's surfaces are ordinary
layer surfaces there, but it offers clients no window-list protocol. Window
management goes through a small Cinnamon extension that Kasual Desktop talks to
over D-Bus (`org.consoledesktop.CinnamonHelper`): it reports the windows with
their PIDs and activates, minimizes and closes them. It also hides the idle
pointer while Kasual Desktop owns `org.consoledesktop.KasualIdlePointer`, as
the GNOME extension does, and reports the banners of Cinnamon's message tray to
the behavioral tests. Cinnamon draws its panels above every window, layer
surfaces included, so the extension disables them, as Expo does, while a layer
surface covering the whole primary monitor is the topmost window there: Kasual
Desktop's Home view. A game or Big Picture on top gives them back to Cinnamon,
which hides them on its own for a fullscreen window.

The packages install it into `/usr/share/cinnamon/extensions/`, `./install.sh`
into `~/.local/share/cinnamon/extensions/`. Cinnamon loads an enabled extension
within the running session, so Kasual Desktop adds it to
`org.cinnamon enabled-extensions` on start and needs no re-login.
