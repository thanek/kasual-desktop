# kasual_kit

Code shared by Kasual Desktop and the apps bundled with it (`apps/`). It ships in the
same package as the core, against the same system PyQt6, so it has no version of its
own: the core and the apps always move together. The session-bus contract below is
the boundary that is versioned.

Every entry point puts `lib/` on `sys.path` relative to its own file, rather than
through `PYTHONPATH`, so nothing leaks into the applications Kasual Desktop launches.

## What is here

| Module | For |
|---|---|
| `navigation` | `Event`, the navigation vocabulary every screen and app reacts to |
| `pad_controls` | `PadButton`, `PadAxis`, `PadTrigger`: the pad's controls, by position; `PadFamily`: whose glyphs are printed on it |
| `pad_interpreter` | `PadInterpreter`: normalized input → `Event`, with thresholds, hysteresis and auto-repeat |
| `pad_frame` | `PadAnalog`, `PadFrame`: one batch of normalized pad changes, and `feed()` into an interpreter |
| `pad_source` | `PadSource` and `pad_source_for()`: where an app's frames come from |
| `kd_pad_source` | Linux: frames from Kasual Desktop over the session bus |
| `pygame_pad_source` | Windows: frames read off the controller, which every app sees there |
| `pygame_pad` | The controller SDL reports, buttons named by its mapping database; shared with Kasual Desktop |
| `pygame_layout` | The Xbox numbering assumed for a controller SDL has no mapping for, and which family a name gives away |
| `menu_shortcut` | `MenuShortcut`: the shortcut that opens the Home menu, as the hint bar draws it |
| `menu_shortcut_pipe` | Windows: an app asks Kasual Desktop for that shortcut, whenever its window comes to the front |
| `named_pipe_api`, `local_clients` | Windows: `NamedPipeApi`, the pipe Kasual Desktop answers its apps, its command line and the tests on |
| `firefox_on_windows` | Windows: where Firefox is, and whether the pad can drive it |
| `signed_pad_extension` | Where the signed Firefox extension is, for a Firefox that takes no other |
| `navigation_feed` | `NavigationFeed`: an app's events with auto-repeat, its live analog state, its raw frames |
| `kasual_bus` | The bus names both sides address |
| `hints` | `Hints`: what a screen tells the player its pad does, buttons named by position (`A` is the bottom face button) |
| `app_hint_bar` | `hint_bar_for()`: an app's hint bar — on Linux Kasual Desktop draws it, in its theme, from the hints the app sends (`kd_hint_bar`); on Windows the app docks a `HintBarWidget` itself |
| `hint_bar` | `HintBarWidget`, the rounded bar drawn with the glyphs of the pad in hand; `BottomDock` floats it over an app window, as far from the bottom edge as Kasual Desktop keeps its own (`KD_HINT_BAR_MARGIN`, set for every app it launches) |
| `glyphs` | `FACE_BUTTONS`, `SHOULDER_BUTTONS`, `glyph_text()`: how each family prints its buttons |
| `hint_bar_geometry` | The hint bar's size and `kasual_desktop_bottom_margin()`, the margin from `KD_HINT_BAR_MARGIN`, without pulling in widgets |
| `corners` | `Corners`: the radii of panes, rows and controls, and the rules they follow; `kasual_desktop_corners()` reads those of the theme Kasual Desktop wears (`KD_CORNERS`, set for every app it launches) |
| `app_colors` | `AppColors`: the theme's colours an app draws with; `kasual_desktop_colors()` reads those of the theme Kasual Desktop wears (`KD_COLORS`, set for every app it launches) |
| `typeface` | `wear_the_typeface_of_kasual_desktop()`: an app writes with the bundled font chosen in Kasual Desktop (`KD_TYPEFACE_FOLDER`, set for every app it launches) |
| `blur` | `blurred()`: a cheap Gaussian blur of a picture |
| `drop_shadow` | `DropShadow`: a shadow or glow under a widget, right at every screen scale (Qt's own effect is drawn wrong below 1) |
| `palette` | The colours Kasual Desktop's chrome shares with its apps |
| `key_presses` | Key presses an app makes to itself, as `QKeyEvent`s to its focused widget — no virtual keyboard, so nothing for the compositor or a key remapper to replay |
| `screen` | Full screen on Kasual Desktop's display |
| `sound_clips` | `SoundClips`: short WAV cues decoded once and played through Qt Audio |
| `fontawesome` | `install_bundled_fontawesome5()`: the bundled Font Awesome 5 fonts in place of the distro's qtawesome ones |

## Why apps do not read the pad themselves

On Linux Kasual Desktop grabs the physical pad. An app could only read the `kasual-vpad`
it re-emits, and that is a uinput device: no driver behind it, its own vendor/product
ids. From there an app cannot tell an `xpad` pad (which names X and Y by their labels,
swapping the two) from any other, nor follow a remap set in Kasual Desktop. Kasual
Desktop knows the pad, so it hands the app controls that are already normalized.
`kasual-vpad` stays for applications that do not use this kit, Steam and games among
them.

## The session-bus contract, version 1

Service `org.consoledesktop.KasualDesktop`, object `/Apps`, interface
`org.consoledesktop.KasualDesktop.Apps1`.

- **`Attach(s app_id) → s`** — called by the app once it is ready, and again whenever
  Kasual Desktop appears on the bus. Kasual Desktop ties the caller's bus name to the
  tile it belongs to: the tile's own process, or the one the caller descends from (a
  helper an app starts, such as the bridge the Netflix kiosk's Firefox runs). From then
  on it sends the caller the pad whenever that tile is the app in front. The reply is
  JSON: `{"version": 1, "pad_family": "playstation", "feeds_pad": true}`; `feeds_pad`
  is false for a process no tile started, which gets no frames at all. Kasual Desktop
  before `feeds_pad` leaves it out.
- **`PadChanged(s pad)`** — a signal to every app, sent whenever Kasual Desktop takes a
  new pad. The payload is JSON: `{"pad_family": "xbox"}`; the family is one of `xbox`,
  `playstation`, `nintendo`, and an app should ignore any other.
- **`PadHolder(s holder)`** — a signal to every app, sent whenever Kasual Desktop's own
  screens (its Home menu over an app, say) take the pad, and when they give it back.
  The payload is JSON: `{"kasual_desktop_holds_it": true}`. While it is true, the app
  gets no frames and Kasual Desktop's own hints are on its bar, so an app drawing its
  own bar should hide it.
- **`ShowHints(s hints)`** — called by the app with what its pad does on the screen it
  shows; Kasual Desktop draws them on its own hint bar, in its theme, while the caller's
  tile is in front and its own screens leave the bar to the app. The payload is
  `Hints.to_json()`, its labels already translated by the app. Controls Kasual Desktop
  does not know are skipped. A caller need not have attached: a helper the app started
  counts as the app.
- **`KeysUsed()`** — called by the app on every key pressed on the keyboard while it is in
  front. Kasual Desktop then draws each hint with its `key`, a hint without one with its pad
  glyph, until the pad is used again.
- **`HideHints()`** — the app wants no bar for now (a video playing, say). Kasual Desktop
  also forgets a caller's hints when it leaves the bus. Kasual Desktop before these two
  methods answers them with an error, which an app can ignore.
- **`PadFrame(s frame)`** — a signal targeted at every caller attached to the tile in front, and only
  while Kasual Desktop's own screens are not using the pad. The payload is JSON:

  ```json
  {"pressed": ["SOUTH"], "released": [], "analogs": {"right_x": -0.42, "left_trigger": 1.0}}
  ```

  Buttons are `PadButton` names, by position (`NORTH` is the top face button on every
  pad). Analogs carry only what changed: sticks and the d-pad in `-1..1` (negative is
  left / up), triggers in `0..1`. Button changes go out at once; analog motion at most
  about 60 times a second, and the last value is never dropped. Names an app does not
  know are skipped, so a newer Kasual Desktop can add controls without breaking it.
