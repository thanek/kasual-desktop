# Themes and appearance

Kasual Desktop's look is set in **Configuration → Personalization**. This
page covers:

- the **theme**: Simple, Glass or System;
- the **accent colour**: System, Default, or one of the tile colours;
- the **rounded corners**: Off, Minimal, Medium or Maximal;
- the **interface effect**: No effect, Smooth or Gel;
- the **wallpaper**;

and two settings from the other tabs: the **interface size** and the **background
sound**. The remaining one, the **font**, is Plus Jakarta Sans by default, with Inter
and Outfit to choose from.

Picking a theme or an accent colour restarts Kasual Desktop at once and brings it
back to the same row of the settings, now in the new look. The corners slider waits
until it has rested for a second, or until the settings are left. While Kasual
Desktop restarts, a curtain with its wallpaper covers the screen, so the desktop
environment underneath stays hidden.

## The themes

| | Simple | Glass | System |
|---|---|---|---|
| Idea | Kasual Desktop's own flat, dark look | translucent panes over whatever is behind them | the dark look of the desktop environment it runs under |
| Panes (menus, dialogs, bars) | solid, with a drop shadow | glass; see [what each desktop gives it](#glass-on-each-desktop) | solid, in the desktop's own colours |
| Tiles | coloured cards | glass lenses over the wallpaper, tinted with the tile's colour; the focused tile bends and blurs more | panels in the desktop's own colours, lit with the icon's colours; the focused tile is tinted and outlined with the accent |
| Light from the edges | none | a rim of light around every pane, button and tile | none |
| Own accent | Kasual Desktop's default (`#88c0d0`) | a light ice blue (`#a8dcff`) | the desktop family's (Adwaita blue, Breeze blue, COSMIC teal, Windows blue) |

### Simple

The default. Opaque dark panes with shadows and colourful tiles, looking the
same on every desktop and on Windows.

### Glass

Panes let through what lies behind them, softened, and are lit at the rim.
How much of that is real glass depends on the compositor: GNOME, with Kasual
Desktop's own extension, gives full refraction; most other desktops blur what
lies behind; the rest get frosting painted by Kasual Desktop itself. The table
below lists them.

Two things look the same everywhere, because Kasual Desktop paints them itself:

- **Tiles** are lenses over the wallpaper, which Kasual Desktop draws in its own
  window.
- **Dialogs and tile menus over the Home view** are lenses over a snapshot of
  the Home view, tiles included, wherever the compositor cannot refract.

Over a running app or game Kasual Desktop cannot see what is behind its panes,
so there it is all down to the compositor.

#### Glass on each desktop

| Desktop | Level | Blur behind panes | Refraction and lit edge | Rims painted by Kasual Desktop | Grain and inner shadow | Limitations |
|---|---|---|---|---|---|---|
| **GNOME** | Liquid glass | yes, live | yes, from the Kasual Helper extension | no, the extension lights the edge | no | while glass is on screen GNOME Shell redraws the whole screen every frame, which costs GPU time; without the extension Kasual Desktop falls back to the frosted level below |
| **KDE Plasma** | Blurred | yes, live (KWin) | no | yes | no | the blur strength is KWin's own (Blur desktop effect), the same for every window; needs KF6 WindowSystem |
| **COSMIC** | Blurred | yes, live (cosmic-comp) | no | yes | no | the blur strength follows COSMIC's appearance settings (frosted); needs KF6 WindowSystem (`kf6-kwindowsystem`, `libkf6windowsystem6`, `kwindowsystem`), recommended by the package; without it, the frosted level below |
| **Hyprland** | Blurred | yes, live (layer rule Kasual Desktop adds at start) | no | yes | no | the blur's look follows Hyprland's own `decoration:blur` settings |
| **SwayFX** | Blurred | yes, live (`layer_effects`) | no | yes | no | the blur's look follows SwayFX's own blur settings |
| **Sway** | Frosted | no | no | yes | yes | Sway has no blur; panes are translucent, so a very bright scene behind them lowers the contrast of white text |
| **Cinnamon** | Frosted | no | no | yes | yes | as Sway |
| **labwc, wayfire** (Raspberry Pi OS) | Frosted | no | no | yes | yes | as Sway |
| **Windows** | Frosted | no | no | yes | yes | as Sway |

**Levels**, from most to least glass:

- **Liquid glass**: what is behind a pane is bent at its edges, blurred,
  saturated and split into colours, live, over anything including games.
- **Blurred**: what is behind a pane is blurred live by the compositor, and
  Kasual Desktop lights its edge.
- **Frosted**: nothing blurs behind a pane, so Kasual Desktop makes it look
  frosted itself: a faint grain across the pane, a soft shadow just inside its
  edge, and the rim of light.

### System

Kasual Desktop dressed as the desktop it runs under, always in dark mode:

| Desktop | Look |
|---|---|
| KDE Plasma | Breeze |
| COSMIC | COSMIC |
| Windows | Fluent (Windows 11) |
| GNOME, Cinnamon, Sway, Hyprland and the others | Adwaita |

Its accent colour is the desktop's own (read from the XDG desktop portal, on
Windows from the registry). When
it changes in the desktop's settings while Kasual Desktop runs, Kasual Desktop
offers to restart to follow it.

## Accent colour

The accent marks what has the focus: the chosen button, the slider, the toggle.

- **System** (the default): the desktop's own accent colour, from the XDG
  desktop portal or the Windows settings. Where the desktop publishes none, the theme's own accent
  is used.
- **Default**: Kasual Desktop's own accent, `#88c0d0`, in every theme.
- **A tile colour**: any colour from the tile palette.

## Rounded corners

How round the corners of panes, buttons and tiles are, from **Off** (square)
through **Minimal** and **Medium** to **Maximal**, which is the theme's own
design and the default. Every theme is scaled the same way.

A theme names the radius of its panes; what stands inside them follows:

- **Next to a pane's corner** (entries of a tile or power menu, rows of a list):
  the pane's radius less the distance to it, so both curves share a centre.
  List rows keep a minimum, so they stay rounded in barely rounded panes.
- **Standing free** (dialog buttons, Home menu entries): a capsule, half as
  round as it is high. Adwaita and Breeze under the System theme keep the
  smaller button corners of their desktop.
- Nothing is rounder than half its height, past which Qt draws square corners.

## Interface effect

How the interface moves. Worn at once, in every theme.

- **No effect**: buttons stay still, dialogs and popovers come and go at once,
  the Home menu just unrolls.
- **Smooth** (the default): things only grow and shrink, gently: the tile under the focus,
  dialogs, popovers and the Home menu.
- **Gel**: the edge the focus leaves through is pulled after it and wobbles back
  into shape; a press squashes the button for a moment. Dialogs, popovers and
  the Home menu spring open and shrink away.

A new effect is an `InterfaceEffect` in `ui/effects/`, listed there and in
`domain/appearance/interface_effect.py`.

## Wallpaper

Your desktop's own wallpaper (the default), a picture of your own, a video of your
own (looped and silent, paused while an app or a game is in front), or an animation:
drifting lights, light waves or nebula. An animation takes its colours from a
palette, from the system wallpaper or from a picture you pick, and has sliders for
its speed and look.

## Background sound

**Configuration → Sound → Background sound** plays music quietly while you
browse the desktop: one of the bundled tracks or a sound file of your own. It fades in gently and stays on when you switch the audio output.

## Interface size

**Configuration → Screen → Interface size** sets how much of the screen's height a
highlighted tile takes, whatever the resolution:

- **Large**: a third.
- **Standard** (the default): a quarter.
- **Compact**: a fifth.

The bundled File Browser follows the chosen size, as it does the theme, the accent, the
corners and the font; other apps do not.

Choosing a size restarts Kasual Desktop at once and brings you back to the
settings. If you set Qt's own scaling
(`QT_SCALE_FACTOR`, `QT_SCREEN_SCALE_FACTORS` or `QT_ENABLE_HIGHDPI_SCALING`),
Kasual Desktop keeps to it and does not offer the sizes. The display scale set in
Windows changes nothing here: Kasual Desktop goes by the resolution alone.
