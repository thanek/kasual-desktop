# Screenshots

Takes screenshots of Kasual Desktop for the README and the docs, on GNOME only.

A screenshot taken in a normal GNOME session leaves out the top bar and the hint
bar. These tools take one in a headless gnome-shell instead, which catches every
window Kasual Desktop shows, along with the Glass theme's refraction. Nothing in
your own session changes: the shell, its D-Bus session and Kasual Desktop run in
a `bwrap` sandbox with a private `/run/user/<uid>`, their own home directory and
their own Kasual Desktop configuration.

## Requirements

GNOME Shell (it supplies `gnome-shell --headless`), `bwrap`, `dbus-run-session`,
ImageMagick (`magick`) for `readme_set.sh`, and write access to `/dev/uinput`, the
same as the behavioral tests need. A virtual gamepad drives Kasual Desktop. Your
own session sees it for a moment too.

## The README set

```bash
PALETTE_PICTURE=~/Pictures/some-picture.jpg tools/screenshots/readme_set.sh
```

This takes the six screenshots shown in the README and writes them as JPEG to
`doc/screenshots/`, with 640 px thumbnails in `doc/screenshots/thumbs/`.
`PALETTE_PICTURE` is the picture two of the animated wallpapers take their colours
from (by default a GNOME wallpaper). Moves marked `rand` pick a different library
tile every time, so no two runs come out the same.

## One screenshot

```bash
tools/screenshots/shot.sh NAME 'PREFERENCES' 'STEPS' WALLPAPER_URI
```

- `NAME`: the file name. The picture goes to `build/screenshots/out/NAME.png`
  (`KD_SHOTS_DIR` moves `build/screenshots`).
- `PREFERENCES`: JSON merged into Kasual Desktop's `preferences.json`, e.g.
  `{"theme":"glass","wallpaper":"animated","wallpaper_animation":"nebula","font":"outfit","roundness":0}`.
  The extra key `_palette_picture` sets the animation's colours from a picture,
  the way *Take colours from a picture* does.
- `STEPS`: the pad presses, separated by commas. Use the method names of
  `tests/behavioral/harness/virtual_pad.py` (`up`, `down`, `left`, `right`,
  `confirm`, `back`, `north`, `home`, ...). `wN` waits N seconds. `randN` makes 1 to N
  random moves sideways.
- `WALLPAPER_URI`: the system wallpaper of the sandboxed session.

Environment:

- `PAD=DUALSHOCK_4` shows PlayStation glyphs. Kasual Desktop picks glyphs by the
  pad's kernel driver, and a uinput pad has none, so only for this sandboxed
  instance `playstation_glyphs/sitecustomize.py` maps a pad without a driver to
  PlayStation.
- `ICON_THEME` is the icon theme for the tiles; by default it is your session's.

Useful moves on the main screen: `north` opens the focused tile's actions; `up`
reaches the power button, and `north` on it opens the power menu; `up` and three
times `left` reach Configuration.

The configuration starts with the Linux starter tiles. The Steam, Heroic and
Lutris libraries come from your home directory through symlinks, so the
screenshots show your own games.

Logs: `build/screenshots/logs/` (`kd.log`, `shell.log`, `sandbox.log`).
