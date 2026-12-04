# Spike: liquid glass with a live blur

Can Kasual Desktop draw glass cards that blur whatever lies underneath them
(the wallpaper, a running game) on every desktop it supports?

`spike_glass.py` shows a transparent full-screen overlay with three glass cards.
Qt paints the cards (tint, edge light, specular sheen). The compositor supplies
the blur under them, asked in its own dialect:

| Desktop  | How the blur is asked for                                           |
|----------|---------------------------------------------------------------------|
| GNOME    | the `kasual-glass-spike` extension, over D-Bus                      |
| KDE      | `KWindowEffects::enableBlurBehind` with a rounded `QRegion`         |
| Hyprland | a layer rule (blur + ignore_alpha) on the `window` namespace        |
| Sway     | SwayFX `layer_effects`; stock Sway cannot blur                      |

Keys: arrows move the focused card, Tab picks the next card, B toggles the blur,
Esc quits. The window closes by itself after three minutes.

On GNOME the look is tuned live (the values are sent with every request, so the
extension never needs reloading for them). Each change is printed as `[glass:look]`.

| Keys | Parameter  | Meaning                                                   |
|------|------------|-----------------------------------------------------------|
| Q/A  | blur       | blur radius under the glass                               |
| W/S  | refraction | how far the rim bends the view outwards, in px            |
| E/D  | bevel      | width of the bending rim, in px                           |
| R/F  | dispersion | chromatic split at the rim, in px                         |
| T/G  | saturation | colour boost of what is seen through the glass            |
| Y/H  | tint       | strength of the white tint and sheen painted by Qt        |

Put something colourful behind it first (a picture, a video, a game) — the
blur is what is being checked.

## GNOME

The extension blurs live clones of the windows stacked below the glass window
and masks them to the rounded card shape (`Shell.BlurEffect` in `ACTOR` mode
plus a `Clutter.ShaderEffect` snippet). The same shader bends the view near
the rim like a lens and splits its colours. The `BACKGROUND` blur mode cannot be
masked: the mask's offscreen buffer hides the framebuffer it reads from.

Install once, then log out and back in (Mutter only loads new extensions at
login):

    cp -r tools/spike_glass/kasual-glass-spike@consoledesktop.org ~/.local/share/gnome-shell/extensions/
    gnome-extensions enable kasual-glass-spike@consoledesktop.org
    python3 tools/spike_glass/spike_glass.py

Checked on GNOME Shell 51 (headless). Remove it afterwards with
`gnome-extensions uninstall kasual-glass-spike@consoledesktop.org`.

## KDE, Hyprland, Sway

    python3 tools/spike_glass/spike_glass.py

The script prints what the compositor answered on every request. Hyprland's rule
syntax changed between 0.53 (`hyprland.conf`) and 0.57 (`hyprland.lua`), so it
tries every known form and prints which ones were accepted. On exit it runs
`hyprctl reload` (Hyprland) or `layer_effects window reset` (SwayFX) to drop
its rules.
