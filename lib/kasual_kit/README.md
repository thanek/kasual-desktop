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
| `pad_controls` | `PadButton`, `PadAxis`, `PadTrigger`: the pad's controls, by position |
| `pad_interpreter` | `PadInterpreter`: normalized input → `Event`, with thresholds, hysteresis and auto-repeat |
| `pad_frame` | `PadAnalog`, `PadFrame`: one batch of normalized pad changes, and `feed()` into an interpreter |
| `pad_source` | `PadSource` and `pad_source_for()`: where an app's frames come from |
| `kd_pad_source` | Linux: frames from Kasual Desktop over the session bus |
| `pygame_pad_source` | Windows: frames read off the controller, which every app sees there |
| `navigation_feed` | `NavigationFeed`: an app's events with auto-repeat, its live analog state, its raw frames |
| `kasual_bus` | The bus names both sides address |
| `key_presses` | Key presses an app makes to itself, as `QKeyEvent`s to its focused widget — no virtual keyboard, so nothing for the compositor or a key remapper to replay |
| `screen` | Full screen on Kasual Desktop's display |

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
  Kasual Desktop appears on the bus. Kasual Desktop ties the caller's bus name to its
  process id, and from then on sends it the pad whenever that process is the app in
  front. The reply is JSON: `{"version": 1}`.
- **`PadFrame(s frame)`** — a signal targeted at the attached app in front, and only
  while Kasual Desktop's own screens are not using the pad. The payload is JSON:

  ```json
  {"pressed": ["SOUTH"], "released": [], "analogs": {"right_x": -0.42, "left_trigger": 1.0}}
  ```

  Buttons are `PadButton` names, by position (`NORTH` is the top face button on every
  pad). Analogs carry only what changed: sticks and the d-pad in `-1..1` (negative is
  left / up), triggers in `0..1`. Button changes go out at once; analog motion at most
  about 60 times a second, and the last value is never dropped. Names an app does not
  know are skipped, so a newer Kasual Desktop can add controls without breaking it.
