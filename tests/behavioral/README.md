# Behavioral tests

End-to-end runs of the choreography Kasual Desktop is actually made of: KD
launches Steam, Steam launches the game, the Home Menu comes back over it. The
files are deliberately not named `test_*.py`, so pytest does not collect them  - 
this suite is run by hand against a live session before a release, not in CI. It
needs a Wayland session, a GPU and real games, and its scenarios may be hardcoded
to one developer machine's library.

It runs on every compositor Kasual Desktop supports. KDE, GNOME, Hyprland, Sway,
COSMIC and Cinnamon are each proven on a live session, the whole suite green on all
six. A
scenario names the windows it needs and the harness picks the backend for whatever
is running.

labwc and wayfire (Raspberry Pi OS) have a backend too  -  the same
wlr-foreign-toplevel connection the product uses. labwc has been run on a
Raspberry Pi 4, without Steam and the web kiosk; there is no backend for its
notification popups yet, and wayfire has not been run at all. It reports no geometry, so there `covers_screen` is always False and only a
window that declares itself fullscreen counts as holding the screen.

## On Windows

```powershell
.\tests_behav.ps1 prepare      # one terminal: KD on a throwaway config, test API on
.\tests_behav.ps1 run          # another: every scenario that runs here
```

`run.py` keeps the list of scenarios covered on Windows (`RUN_ON_WINDOWS`); the rest are
reported as `SKIPPED`. The differences
from Linux:

- **The pad** is a virtual Xbox 360 pad, or a DualShock 4 in `pad_layouts`, from the ViGEmBus
  driver (`vigem_pad.py`), and **the mouse** moves the real pointer (`windows_mouse.py`). Nothing
  grabs a pad on Windows, so Steam and every other running app see its presses too.
- **The test API** of KD and of the File Browser answers on a named pipe instead of D-Bus
  (`kd_transport.py`).
- **The keyboard** is `SendInput` (`send_input_keyboard.py`): the keys go to the window that
  has the focus, as a real keyboard's do.
- **Other applications' windows** come from `sources/win32.py`: window events say when to look,
  `EnumWindows` says what is there, from the top down.
- **The focus** goes to KD's Home menu when it opens over a game, so the game is checked for
  staying right beneath KD rather than for keeping the focus.
- **KD sinks its Desktop** beneath every other window by the window order, not by a layer. The
  taskbar shows over it while a plain window has the focus.
- **The fake game** runs in copies of `python.exe`, one named after each tile
  (`named_interpreter.py`), because KD knows a window's app by its executable. It reads the
  pad through XInput. The tile's process tells the launch nothing when it ends, so the
  windows go only if KD closes them itself.
- **Steam** is found through the registry (`HKCU\Software\Valve\Steam`), so the CEF debug
  flag goes to its install folder. A game's window is known by `SteamAppId` in the
  environment of its process, while KD itself goes by the game's folder and its
  `appmanifest`, so the two do not share a mistake.
- **The HUD** is RTSS. `steam_game` checks it when RTSS runs, started before the scenario.

It needs ViGEmBus and the `vgamepad` package, and `websocket-client` for the Steam
scenarios. Set the variable first: without it the setup of `vgamepad` runs, even on
`pip download`, the installer of an older ViGEmBus and replaces the driver you have.

```powershell
$env:VGAMEPAD_SKIP_VIGEMBUS_INSTALL = 'true'
.\venv\Scripts\pip install vgamepad websocket-client
```

## Why this exists

The unit suite covers KD's logic (parsing, filtering, command building, factory
wiring) and passes 1200+ tests. It does not cover what actually broke:

- **KD's surfaces stacked against windows we do not own.** The Witcher 3's RED
  Launcher (and, before it, Kingdom Come's splash) is an ordinary, non-fullscreen
  window that pops up over Steam and disappears once the engine takes the screen. They forced the
  ceding rework (`cede_depth`) on both GNOME and KDE.
- **Whether a piece of KD is really on screen.** A widget that is "shown" is not
  necessarily the current page of a stack; a surface that is mapped is not
  necessarily on top.
- **Whether the pad KD re-emits reaches the application in front.** KD grabs the
  physical pad exclusively and hands applications a `kasual-vpad` of its own making.
  Nothing about that is visible to a unit test, and a launch from a tile barely
  exercises it  -  `steam_game_via_bpm` navigates the whole of Steam's UI with it.
- **The choreography end to end**, across three processes we only partly control.

The point is to establish "X is on the screen right now"  -  including for windows
we do not own  -  and, as far as possible, **without looking at pixels**.

Three production bugs were found by this harness within a day of it working, each
one living in code the unit suite was happy with: the Home chrome left floating
after the controller was unplugged, the Desktop resurfacing itself with no
controller to drive it, and a domain port silently satisfied by an inherited Qt
method.

## Why not an off-the-shelf tool

- **Squish**  -  the commercial standard for Qt; introspects our own widgets, but is
  weak at driving foreign applications (Steam, the game). Expensive.
- **dogtail / AT-SPI**  -  introspection through accessibility; works for Qt
  (`QT_ACCESSIBILITY=1`), but games implement no accessibility. Brittle.
- **openQA**  -  conceptually the closest (it tests whole KDE/GNOME sessions in a
  VM with screenshots and "needles"), but it is heavy machinery, and a GPU-passthrough
  VM for games is a project of its own. We borrow its needle model, not the tool.
- **Playwright / Selenium**  -  web only. Worth noting as calibration: Playwright's
  `toBeVisible()` means "non-empty bounding box and not `display:none`"  -  it does
  not check occlusion by another window either. The confidence people are used to
  in HTML is reached structurally, not by magic.

So: a thin harness of our own. Two properties of KD make that cheap  -  it is driven
100% by gamepad (evdev), and it already ships IPC clients for the compositors in
`src/infrastructure/`.

## What "visible" means without a screenshot

### Layer 1  -  the Qt tree (our own windows; the DOM equivalent)

Stacked-view questions are settled inside KD: `QWidget.isVisible()` gives
effective visibility, plus geometry, `visibleRegion()`, sibling z-order. Exposed
out of process by KD's **test API**  -  `ShellIntrospectionService`, a read-only
D-Bus endpoint behind `KD_TEST_API=1` that answers with the tiles, the focus, and
which shell surfaces are on screen. (For hands-on diagnosis there is also
**GammaRay**, KDAB's "DevTools for Qt".)

### Layer 2  -  the compositor's scene (our windows and everyone else's)

- **KWin**: the scripting API (JS over D-Bus) gives `workspace.stackingOrder` with
  geometries, and per-window signals to drive an event watcher. **Caveat, learned
  the hard way: layer-shell surfaces do not appear there at all**  -  KWin's
  scripting API exposes toplevels only, so KD's own Desktop, header and hint bar
  are invisible to it. Their stacking can only come from KD itself (layer 1).
- **Hyprland**: `hyprctl layers -j` (layer-shell surfaces per output and layer)
  plus `hyprctl clients -j` (windows, fullscreen, workspace). The layer-shell
  protocol guarantees that the *overlay* layer renders above fullscreen, so
  "mapped on overlay ⇒ above the game" is a deductively sound inference.
- **GNOME**: the bundled Shell extension can read Clutter's actor tree  -  literally
  the compositor's scene graph (`global.get_window_actors()`, and per actor its
  visibility, opacity and paint order). The deepest introspection of the four; the
  extension can expose a test endpoint over D-Bus.
- **Sway**: `get_tree` has a `visible` field for toplevels, but barely exposes
  layer-shell  -  the shallowest of the four.

### Layer 3  -  the protocol (the compositor admits it painted)

**wp_presentation** gives a client `presented` (with a vsync timestamp) or
`discarded` per frame, so KD could learn from the compositor that a frame of, say,
the Home Menu actually reached the screen. Weaker signals: frame callbacks
(`wl_surface.frame`, throttled for invisible surfaces) and xdg-shell's `suspended`
state (toplevels only, not layer-shell). Not built yet.

### Layer 4  -  pixels (the last line, not the foundation)

Structurally we cannot establish: (a) that another surface *on the same layer* did
not come out on top; (b) that the pixels left the GPU unmangled (alpha=0, a black
frame); (c) **what is in a foreign window's frames**  -  a game's content exists only
as pixels.

When needed: capture from the compositor (it must include layer-shell!)  -  `grim` /
`wf-recorder` on wlroots, `spectacle -b -n -o` or the `org.kde.KWin.ScreenShot2`
D-Bus API on KDE, the Shell's D-Bus API on GNOME; universally, a PipeWire stream
through the ScreenCast portal. Assertions by template matching (OpenCV
`cv2.matchTemplate`, threshold ~0.95) against reference crops kept in the repo
(openQA's needle model). For fleeting things such as splashes, record the whole run
and analyse frames afterwards ("there exists a frame in which the needle matches"),
which doubles as a debugging artifact for every failure. Before building any of
this: sanity-check on each compositor that the capture really does include our
layers.

## Foreign applications (Steam, Proton/Wine games)

A *game* is a black box committing buffers, and the ceiling of inquiry there is layer
2 plus the graphics stack. **Steam is not.** Its Big Picture UI is Chromium (CEF), and
with `~/.local/share/Steam/.cef-enable-remote-debugging` in place before it starts, it
speaks the Chrome DevTools Protocol on `localhost:8080`  -  a real DOM, with the focus
in it. So the one foreign application we must *drive* is also the one that can be read
back, and `steam_game_via_bpm` checks every pad press against what Steam says it did.

The structural signals available for the rest:

- **Window identity and lifecycle**: a toplevel's `app_id`  -  Steam games get
  `steam_app_<appid>` (Sheepy: `steam_app_1448600`)  -  plus
  title, geometry, fullscreen. Event sources: KWin scripting signals (KDE),
  wlr-foreign-toplevel-management (wlroots), Mutter/Clutter signals in the
  extension (GNOME).
- **Proof of rendering**: MangoHud (already integrated in KD) sits in the game's
  render loop and logs FPS to CSV (`MANGOHUD_LOG`), so "the game has been rendering
  >0 FPS for ≥5 s" is assertable without a single pixel. Not wired into the harness
  yet  -  today a fullscreen window is taken as proof enough.
- **The launch pipeline**: the process tree (reaper → proton → wine), Steam's logs,
  `PROTON_LOG=1`. Each stage of failure  -  KD never started Steam, Steam never
  started the game, the game never mapped a window  -  has a different structural
  signature.

Every game scenario plays one Steam game, so one installed game covers the suite:
Sheepy: A Short Adventure by default, The Witcher 3 with `--game w3`. Sheepy is free,
about 100 MB, Windows-only (so Steam runs it through Proton on its own), takes the screen
without a launcher or a settings dialog first, and plays with a pad  -  so the suite runs
on a Steam account of its own, with nothing bought. The Witcher 3 stays for a run on an
account that owns it, with `--launcher-skip` in its Steam launch options so its RED
Launcher never shows: the scenarios check that before they start, and the `fake_game_*`
scenarios cover what the launcher used to (see below). Two of them (`steam_game`,
`steam_game_cold`) launch through the game's KD tile, whose `.desktop` runs
`steam steam://rungameid/<appid>`  -  the shortest path, and the one a tile is for. The
third (`steam_game_via_bpm`) goes through Steam's UI on purpose, because that is the only way to
prove something no tile launch can: **that the pad Kasual Desktop re-emits actually
reaches a foreign application in the foreground.** KD grabs the physical pad
exclusively (`EVIOCGRAB`) and re-emits it as `kasual-vpad`; a tile launch hands the
screen to a game and stays out of the way, so it barely exercises that path.

Driving Big Picture blind would indeed be the most brittle step imaginable. Driving it
with a read-back is not: Steam is asked after every press where its focus went, and a
press that lands nowhere fails the run on the spot instead of launching the wrong game.
The one exception is A on the game's tile: Steam loses a press made during its intro, so
while the focus still sits on the tile A is pressed again, and the run reports it.

## The splash / launcher case  -  what the right assertion is

A splash is a short-lived, non-fullscreen toplevel: it maps over Steam, lives for
a moment, disappears, and the game's fullscreen window takes the screen. Three
things follow.

1. **"The splash's toplevel mapped" is too weak an assertion.** It stays true even
   if the bug comes back and KD covers it. The real one is *"the splash is mapped
   AND nothing of KD is above it in the composition order"*  -  i.e. ceding worked.
2. **The window is short-lived, so the watcher must be event-driven** (subscribed
   to signals), never polling. A one-second poll can miss a splash entirely. This
   decides the architecture.
3. **A launcher is the sharper test.** Where a splash is passive, a launcher *waits
   to be activated*. A splash covered by KD is merely invisible; a launcher covered by
   KD, or left without the keyboard focus, is unusable, and the run cannot go on.

The suite used to get its launcher from The Witcher 3, and paid for it: the RED
Launcher ignored presses now and then, switched itself to an advert for the next game,
and left locks behind that started the game twice. Its place is taken by
`fake_game/`, a launcher of our own that behaves the same way on purpose and reports
what it saw. Its tile starts it detached, the way Steam starts a game, so its window
comes from outside KD's process tree and KD can only know it by its app id. Its
launcher is a plain window with "Play" on A, its game a fullscreen title screen, and
it reads `kasual-vpad` itself, counting every press that arrives while its window has
no keyboard focus. Both questions are then asserted outright: KD sunk under the
launcher (structurally, from KD's state), and A reaching it with the focus (from the
launcher's own report). Its first run found that KD gave the focus only to windows of
the tile's own processes, so on GNOME and COSMIC a launcher from outside the tree got
none  -  a likely cause of the RED Launcher ignoring every press on COSMIC, long taken
for a flake.

## The harness

```
tests/behavioral/
  run.py         the entry point: scenario names, or --list
  scenarios/     one module per scenario  -  nothing but the run itself
  harness/       everything the scenarios are made of
  harness/sources/  one window backend per compositor
  artifacts/     one JSON per run: the steps, the window events, KD's own states
```

Inside `harness/`:

- **Input driver**  -  `virtual_pad.py`: a virtual gamepad through `evdev.UInput`,
  shaped like an Xbox 360 pad by default, so `grabbable_layout` accepts it and KD
  grabs it like a real one. No screen coordinates anywhere, and precise control of
  press duration (the Home hold and its shorter counter-example). Other profiles
  (a DualShock 4, a generic USB pad in analog and digital mode, a Logitech F310 and an
  8BitDo Pro 2 in their D modes) are what `pad_layouts` drives the Desktop with.
- **Window source**  -  `window_source.py` and `sources/`: every window the run does
  not own. The port promises a *set* of windows  -  `{id, title, app_id, pid,
  fullscreen, covers_screen}`  -  and not their z-order, which Hyprland and Sway do
  not expose and no assertion here needs: "who covers whom" is answered from KD's
  own state (`desktop_sunk`, `desktop_mapped`), the same on every compositor.
  `kd_cover.py` adds what Hyprland knows of KD's layers (`hyprctl -j layers`); Sway
  lists none.
  Events are pushed, never polled, so a window that lives for a moment  -  a splash  - 
  cannot be missed; `wait_for()` consumes them sequentially, which makes a chain of
  waits assert the *order* of what happened.
    - `sources/kwin.py`  -  a script injected into KWin's `/Scripting`, reporting the
      full `workspace.stackingOrder` on every window event.
    - `sources/gnome.py`  -  the Kasual Helper extension's `WindowsChanged` signal
      (Mutter offers clients no window API at all). The stream is off until the
      harness asks for it, so a normal session pays nothing for it.
    - `sources/hyprland.py`  -  Hyprland's `socket2` event stream; and
      `sources/sway.py`  -  `swaymsg -t subscribe -m`. On both the event carries no
      window list, so each lifecycle event resnapshots from `hyprctl -j clients` /
      `swaymsg -t get_tree`.
    - A compositor with no adapter: scenarios that read windows declare
      `require.window_source()` and refuse to run; the rest  -  the pad and KD's own
      state  -  run anywhere.
- **KD introspection**  -  `kd_client.py`: reads the shell's state from KD's test API
  (tiles, focus, surfaces, and the Home menu's sections, cards and cursor) and keeps
  every answer for the artifact. It also checks the shape of what comes back: a KD
  older than the harness is caught before the run, not by a `KeyError` halfway
  through it.
- **Navigation**  -  `navigation.py`: moves the tile focus with the pad, reading the
  focus back from KD after each step, so a dropped press fails loudly instead of
  launching the wrong tile.
- **Steps against KD**  -  `shell.py`: the Home view, launching a tile, where KD is
  while a splash or a game is up, and whether the Home Menu came back over it.
- **Steps against the game**  -  `game.py`: `SteamGame`  -  the windows of a
  `steam_app_<appid>`, the processes behind them, and the way out. Building one
  registers its own shutdown with the session.
- **Steam's controllers**  -  `steam_controllers.py`: when Steam has the focus and the pad
  still moves nothing, the run keeps in the artifact (`steam_controllers`) what Steam's
  `controller.txt` says since Steam started, and which input devices exist, who may open
  them and who has them open. Devices the account may not open mean its session lost the
  seat, to a login screen for one: logind hands the access over with it, and a Steam
  started then finds no controller, while Kasual Desktop keeps the pad it already opened.
- **The game**  -  `steam_games.py`: the games a run can play (Sheepy, The Witcher 3),
  each with its appid, tile and name and whatever it needs besides  -  for The Witcher 3,
  starting without its RED Launcher (`--launcher-skip`, read from Steam's
  `localconfig.vdf`). `run.py --game` picks one before the scenarios load; the seed
  brings a tile for Sheepy, the default, and for every other one Steam has installed.
- **The fake game**  -  `fake_game.py`: `FakeGame` drives one of the fake game's tiles.
  Each tile starts `fake_game/app.py` in its own mode with an app id of its own, so the
  windows of one mode are never taken for another's. It reads what the app publishes
  (its stage and the presses it got, with and without the focus) and watches its
  windows: splash, launcher and title screen.
- **Steps against Steam's UI**  -  `steam_ui.py`: `SteamUI` reads Big Picture's focus
  over the DevTools Protocol, and `CefDebugging` puts the debug flag in place for the
  run and takes it away afterwards  -  an open debug port is not something to leave
  behind on someone's desktop. Read-only by design: Steam *could* be driven from here
  (the protocol dispatches input, and `SteamClient` is right there), but then the run
  would prove something about Steam's DOM instead of about KD's re-emitted pad.
- **Steps against the File Browser**  -  `file_browser.py`: `FileBrowserClient` reads the
  bundled browser's own test API (published only under `KD_TEST_API=1`, which it
  inherits from the KD that launched it)  -  where it is and what its cursor is on  -  so
  "I walked its folders" is a fact, not a guess at an unchanging window title.
- **Steps against popups**  -  `popups.py`: the desktop's own notification popups, on
  screen and waiting their turn, read through a `PopupSource`; `sources/gnome_popups.py`
  asks the Kasual Helper extension, `sources/plasma_popups.py` takes the notifications
  Plasma has not closed (`NotificationClosed`) while KWin maps a popup window for them.
- **The run**  -  `session.py`: bring-up, teardown, artifact, exit code. A scenario
  body starts with KD already on the Home view and both sources of truth open, and
  may give up anywhere by raising `ScenarioAborted`  -  the teardown still runs.
- **Preconditions**  -  `requirements.py` (see below).
- **Verdicts**  -  `report.py` (`PASS`/`FAIL`/`WARN`/`INFO`); every wait in the
  harness is a named constant in `timeouts.py`.
- **Live progress**  -  `progress.py`: the wait a step is in, its elapsed seconds and its
  budget, on one refreshing line  -  so a long silent wait (Steam coming up, shaders
  compiling) reads as progress, not a hang. `--notify` also raises a desktop
  notification for the long ones, the one message that carries past a fullscreen game.

Two sources of truth, deliberately: other applications' windows come from the
compositor, KD's own layer-shell surfaces come from KD.

### Writing a scenario

A module in `scenarios/` exporting a `SCENARIO`: what it needs, and what it does.
The runner discovers it by import  -  there is no registry to edit.

```python
GAME = steam_games.chosen()

def _body(session: Session) -> None:
    game = GAME.claim(session)
    shell.launch_tile(session.kd, session.pad, GAME.tile_id)
    window = game.wait_fullscreen()
    game.check_process(window)
    shell.check_kd_ceded(session.kd)
    shell.check_home_menu_over_game(session.kd, session.pad, game)

SCENARIO = Scenario(
    name='steam_game',
    title=f'launch {GAME.name} from its tile, recall the Home Menu over it',
    body=_body,
    requires=(
        require.window_source(),
        require.command('steam'),
        GAME.installed(),
        *GAME.needs,
        require.tile(GAME.tile_id),
    ),
)
```

A scenario must launch the app **through KD**, never through `steam://rungameid/…`
directly: the whole hide choreography (DeferredHide, CedeDepth) is armed only
inside `AppLifecycle.on_tile_activated`, so a launch from the side leaves the
HomeHeader and the hint bar sitting on top of Steam  -  which is exactly the bug the
first draft of this suite "passed" through.

### The scenarios

- **`minimize`**  -  the Home menu, Minimize, the bare desktop, BTN_MODE, and back. No
  application at all, and the only scenario whose subject is KD alone. What it guards
  is a failure invisible from inside KD: a Desktop that believes it is minimized while
  its chrome still floats over the DE looks perfectly fine to itself, so the assertions
  are about *absence*  -  no tiles, no wallpaper, no header, no hint bar, no menu.
- **`pad_layouts`**  -  the virtual pad swapped for a DualShock 4 (sticks 0..255), then a
  generic USB pad with joystick-style buttons in analog mode, then the same pad in
  digital mode, where its d-pad arrives on the stick axes. A Logitech F310 and an 8BitDo
  Pro 2 in their D modes follow: their face buttons come in an order of their own, taken
  from SDL's mapping database and not from hardware. Each one moves the tile cursor with
  the d-pad and the left stick, and opens and closes a tile menu. On Windows it is the
  DualShock 4 alone: ViGEmBus plugs in no other pad but the Xbox 360 one.
- **`file_browser`**  -  tile → the bundled File Browser → walk a folder's icon grid → open
  the user's folders from the sidebar → Home menu → Close → back on the Desktop. The run
  puts a temporary file in each of those folders (Desktop to Downloads), asks the system
  itself where they are (`user_folders.py`), and removes the files afterwards. The folder is the run's own, made in the home
  directory and removed afterwards, a picture and a short video (`samples/`) among its files,
  each of which has to get a thumbnail. It holds 14 files, because up and down once missed the column
  only in a folder that fits without scrolling. The run finds where the second row starts
  by pressing right until the cursor wraps, then demands that up and down travel exactly
  between that icon and the first. The full life of a bundled app, and the one scenario
  that reads *both* ends of the pad's journey: KD says the press left its hands, the
  browser's own test API says it arrived. Closing goes through the Home menu's confirm,
  so the run reads the question and which way it is aimed before answering it.
- **`fake_game_*`**  -  the fake game, one scenario for each way it can behave, with a tile
  and an app id of its own. Each starts from its tile, finds the launcher a plain window
  from outside KD's process tree with KD's Desktop sunk beneath it, and needs A to reach
  the launcher *with* the keyboard focus; each ends with the game closed from the Home
  Menu, its windows gone and the Home view back. They need no Steam and no game, and
  `./tests_behav.sh run 'fake_game_*'` runs them all.
  - **`fake_game_fullscreen`**, straight to fullscreen: the launcher, then the
    fullscreen title screen with KD off the screen and the Home Menu over it.
  - **`fake_game_windowed`**, a plain window first: the title screen opens in a plain
    window and goes fullscreen by itself five seconds later, the way The Witcher 3 does
    under Proton. Until then KD must stay sunk beneath the plain window, which must get
    the focus.
  - **`fake_game_slow_start`**, a slow start: the launcher maps eight seconds late, past
    the five KD waits for a launched app's window before it gives the screen up blind,
    and after A the game loads three seconds with no window at all, the way the RED
    Launcher hands over to The Witcher 3. KD must not come back over the screen through
    that gap.
  - **`fake_game_launcher_stays`**, a launcher that stays: the launcher stays open under
    the game, the way Steam and publishers' launchers do, and B in the game quits back
    to it. KD must still be sunk beneath the launcher, which must get the focus, and
    Close must take it away too.
  - **`fake_game_splash`**, a splash first: a borderless splash for three seconds, then
    the launcher that replaces it, a window KD did not see when the app first showed up,
    so the one most likely to be left without the focus.
- **`steam_game`**  -  the game's tile → a warmed Steam → the game → the Home Menu over it, where the in-game
  HUD toggle is exercised (the one place a game is already up to test it against). The
  warm-up starts Steam with `MANGOHUD=1`, because it is the running client  -  not the
  `steam://` forwarder KD spawns  -  that starts the game, and a game without the layer
  gets no toggle at all. On a machine without `~/.config/MangoHud/MangoHud.conf` the HUD is left
  unchecked, and the run asserts instead that the menu offers no HUD slider.
  On Windows Steam sees the Guide button too, so the run also reads Steam's log: Steam must
  ignore the hold that opens the Home Menu, and a hold it still answers must not open it.
  The first Guide press in a game since Steam started is left out: Steam answers it on the
  way down, and KD closes the menu it opened. `steam_bpm` checks that one.
- **`steam_game_cold`**  -  the same tile, but with Steam **cold**: the `steam://rungameid` URL
  brings Steam up in whichever UI it was last left in, and may drop the launch; only
  then does the run need Big Picture, and pushes the game through it with the pad. Here KD launched the *game*, not Steam, and does not take Big
  Picture for the app it waits for: it keeps the Home surface mapped below Steam until
  the game takes the screen.
- **`running_tile`**  -  tile → File Browser → "Return to Home screen" with it still
  running → close it from the tile's own popover. The other way out of an app and the
  other way of ending one: `file_browser` never leaves the app, this one walks away and
  meets it again as a tile that knows it is running.
- **`menu_commands`**  -  `show-menu`, `hide-menu` and `toggle-menu`, the commands a user binds
  to a global shortcut, with a virtual keyboard. The menu they open must take the keyboard,
  on the Home view and over the File Browser, and closing it, by command or with Escape,
  must give the keyboard back to the app. Real keys are pressed and both cursors read back,
  the menu's and the File Browser's, because only the compositor decides who hears them.
- **`keyboard_navigation`**  -  real keys must move the tile cursor for as long as the
  Desktop is on screen, and again after KD was minimized and recalled. KD reads
  the pad whether its surface has the focus or not, so only a keyboard shows a Desktop
  that is visible but not focused.
- **`tile_color`**  -  tile → Settings → another color. The tile must be painted with it
  at once, with the settings still open, and keep it after B. The color is read from the
  tile's resolved Qt style, not from the catalog. It writes to the catalog, so it refuses
  to run unless KD was started on a throwaway config (`./tests_behav.sh prepare`).
- **`notification_popups`**  -  real notifications, a pad and nothing else. With KD
  minimized, an ordinary popup must leave on its own; over the Home view a critical one
  must stay, and opening the notifications list must clear it together with the one
  sent after it (queued on GNOME, stacked on Plasma), each listed exactly once. It
  minimizes KD for the ordinary popup because GNOME and Plasma both hold those back
  while anything is fullscreen. On GNOME mouse or keyboard input hides popups with or
  without KD, so the run reads the session's idle time and fails rather than pass on
  input it did not expect; Plasma times its popups out on its own clock and offers no
  idle time on Wayland, so there the step is only reported, and so does Cinnamon, whose
  message tray the Kasual Helper extension reports (`Banners`).
- **`parked_mouse`**  -  a virtual absolute mouse swept up the screen until its hover lands
  on a library shelf, then left there while the pad takes the focus back to the tiles.
  The tile menu opening and closing, KD hiding as its pad goes and coming back with it
  must all leave the focus on the tiles: KD's own surfaces mapping under a resting
  pointer, or the pointer seen through another of them, are no hover. Skipped where KD
  shows no shelf, which takes hiding every library in Configuration → Libraries.
- **`pointer_hiding`**  -  a virtual pad, a virtual absolute mouse and a watch on whether
  the desktop draws the pointer. With the pad connected the resting pointer must hide,
  and moving the mouse must bring it back  -  over KD, and over the File Browser launched
  from its tile. Over its own surfaces KD hides the pointer itself, on every desktop, so
  only the File Browser proves the desktop's own hiding that KD switches on for the
  windows of other apps  -  it is a plain Qt window that never hides the pointer by
  itself. Not any window will do: Konsole, for one, hides an idle pointer on its own.
  What the eye sees is not evidence  -  in a virtual machine the viewer draws the host's
  pointer over a guest that has hidden its own. The mouse stands in the middle of the
  monitor KD lives on; the middle of the whole desktop can fall on the seam of two
  monitors. KDE compares a Spectacle capture taken with the pointer against two taken
  without it, around that spot. GNOME asks the Kasual Helper extension (`PointerState`)
  whether Mutter's cursor tracker shows a pointer image: on real hardware the cursor
  lives on its own plane, which the Shell's screenshots leave out. The run first proves
  the watch sees a moving pointer at all, and gives up otherwise. Failed steps keep
  their evidence in `artifacts/`. Cinnamon asks its Kasual Helper extension the same way;
  Sway and Hyprland compare grim captures. Windows asks desktop duplication, because
  `GetCursorInfo` calls a pointer hidden by the magnifier's switch, the one KD uses there, a
  visible one. COSMIC has no pointer backend yet.
- **`only_kd_on_screen`**  -  on the Home view, and again with the Home menu open, every
  pixel of the screen must be Kasual Desktop's. KD floods what each of its shown surfaces
  paints with one colour (`FloodSurfaces` in the test API, the one call there that changes
  anything, and only how the surfaces look), keeping their transparency, and the harness
  captures the whole screen: any other colour is a panel, dock or popup of the desktop
  environment over KD or between its surfaces, or a gap no surface covers. It lists the
  foreign regions and keeps the capture in `artifacts/`. Captures come from Spectacle
  (KDE), grim (Sway, Hyprland, COSMIC), `org.cinnamon.Screenshot` (Cinnamon) and the Kasual
  Helper extension (`Screenshot`, GNOME), all without the pointer.
- **`steam_game_via_bpm`**  -  the Steam tile → Big Picture → Steam's own UI, walked with the pad
  and read back after every press → the game → and back out through the Home Menu.
  Steam reads its gamepad only while its own window holds the focus, so the run also
  asserts that KD gave the focus away. Then a "Close" press must end the game, whose
  window KD can only *ask* to go; "the game closed" is judged by the game's own process
  and window. Closing Steam itself is `steam_bpm`'s.
- **`steam_bpm`**  -  the Steam tile → Big Picture alone, no game: KD must get off the
  screen entirely (desktop, header and hint bar), name Steam as what is in front, and
  leave the pad to Steam, read back as a moved focus. The Home Menu held over Big
  Picture offers Return, Close and Home; Return must leave nothing of KD over Steam
  again, and Close must end Steam, whose process group KD started and owns, and bring
  the Home view back. Needs only a logged-in Steam, not running, and a Steam tile.

- **`web_kiosk`**  -  the web kiosk (`apps/web/web.sh`, Firefox in kiosk mode with the Kasual
  Desktop Pad extension) opened from a tile of the seed on a page the harness serves itself,
  `tests/behavioral/harness/kiosk_page.html`, so no streaming service is involved. The page
  reports back what happened to it: whether it is shown in kiosk mode, every focus and click,
  and how many pad frames Kasual Desktop has sent the extension over the native messaging
  bridge. The run asserts a fullscreen `kasual-web-127-0-0-1` window, that Kasual Desktop feeds the pad
  to it, a walk around the page's grid with every press read back and carried by a pad frame
  (not by the Gamepad API, which Firefox also offers), and A on the focused tile. Then down to
  the text field under the grid: A opens the extension's on-screen keyboard, which only types,
  so every letter of `test` read back from the field proves it open and following the pad; Y
  types a space and X deletes it. LB switches to capitals and back (`T`, `t`), Shift turns
  digits and punctuation into symbols (`%`, `_`, then `=` with Shift off), and the right stick
  moves the caret: a key typed three steps back lands in the middle, X deletes behind it. B
  closes the keyboard, proved by up moving the page's focus again instead of the keyboard's
  cursor. Then down to the text area, which holds a long line between two short ones: the right
  stick moves the caret up onto the long line and back down, Y types a space at each spot and
  X takes the last one back, every value read back whole. RT (Done) closes the keyboard, proved
  by up reaching the text field. Close from the Home menu ends the run. The extension serves the page only when the bridge says Kasual Desktop runs
  with `KD_TEST_API=1`; the kiosk runs on a profile inside the throwaway config. On Windows the
  tile runs `apps/web/web.py`, and the run lends Firefox the repository's extension, unsigned,
  over Marionette (`marionette.py`, switched on in the tile's environment alone).

A scenario that fails for a reason outside Kasual Desktop sets `ignored_because` on its
`SCENARIO`: a full run skips it and says why, naming it still runs it. Currently none.

A scenario whose feature Kasual Desktop does not implement on some desktops yet lists
them in `not_implemented_on` (compositor names, as `detect_compositor()` reports them): a
run on one of them reports it as `SKIPPED`, which fails nothing, even when it is named  - 
work on the feature starts by taking the desktop off that list. `notification_popups`
and `pointer_hiding` skip COSMIC. A scenario can also name a machine it does not support at all in
`unsupported_when`, a check that returns why: `web_kiosk` skips where Firefox is a snap
(Ubuntu's default), which Kasual Desktop refuses to run its web kiosk with  -  it shows the user why
instead of launching the tile. `only_kd_on_screen` skips COSMIC where grim predates
ext-image-copy-capture (before 1.5, Ubuntu 26.04's), the only capture cosmic-comp offers.

## Preconditions

Scenarios **declare** what they need rather than documenting it, so the list below
is generated, not maintained: `python3 tests/behavioral/run.py --list` prints it,
and a requirement that can be checked is checked before the run touches the screen.
`[!]` marks the ones no code can confirm  -  a game being installed, a session being
logged in  -  which are printed and left to the person at the keyboard.

Every scenario needs:

- A Wayland session Kasual Desktop supports. The pad and KD's own state can be read
  anywhere; the windows of *other* apps need a backend for that compositor  -  KWin,
  Mutter, Hyprland and Sway each have one. On GNOME the
  Kasual Helper extension has to be enabled: without it KD has no window manager,
  and a run would not fail  -  it would pass against a KD that is not doing its job.
- `/dev/uinput` writable (the `input` group, or a udev rule)  -  as KD itself needs.
- **[!]** No physical gamepad connected: KD grabs the first pad it finds, and it
  must find the virtual one.
- Kasual Desktop already running, started with `KD_TEST_API=1`  -  checked from the
  single-instance lock (`~/.local/cache/kasual/kasual.lock`) and one call to the
  API. Both failures are told apart, because they need different fixes: KD is not
  running at all, or KD is running but was started without the test API  -  which a
  packaged, menu-launched instance always is, and which nothing about it betrays
  until you notice it never answers.

`file_browser` needs only a KD tile for `files` that launches the **repo's** copy of
the browser  -  the one that publishes the test API (an installed copy under `/usr/share`
does not).

`steam_game` additionally needs:

- Steam installed, **[!]** logged in, with the game installed (Sheepy, or The Witcher 3
  under `--game w3`, which also needs `--launcher-skip` in its launch options).
- A KD tile for the game (`TestGame.tile_id`, matched against the `.desktop` stem or
  the displayed name; on a miss the error lists the tiles that exist). The seed brings
  it.

`steam_game_cold` needs the same tile and game, but with Steam **not running** (the cold start
is the whole point) and **[!]** the game among Big Picture's recent games  -  the row the
push walks when the cold start drops the launch.

`steam_game_via_bpm` needs instead:

- A KD tile for Steam, whose `.desktop` opens `steam://open/bigpicture`  -  the desktop
  UI is not pad-navigable, and this scenario is about the pad.
- Steam **not running**: the debug flag is read at startup and only then, so the run
  has to be the one that starts it. (It puts the flag there itself, and removes it
  afterwards if it was not there already.)
- **[!]** The game among Big Picture's recent games on the home page  -  that is the row
  the run walks.

The list grows with the suite, and it grows in the scenarios: a YouTube scenario
will want a logged-in session in the YT app, and it will say so in its own
`requires`, not here.

## Running it (any supported compositor / Wayland)

Beyond what Kasual Desktop itself needs, the Steam scenarios read Big Picture back
over the Chrome DevTools Protocol, which takes one extra package:

```
pip install websocket-client        # NOT "websocket"  -  see below
```

Two different PyPI packages install a module called `websocket`. The wanted one is
**`websocket-client`**; there is also an abandoned stub simply named `websocket`
that has none of its functions, and whichever was installed last owns the name. The
import succeeds either way, so `require.steam_devtools_client()` checks for the
functions rather than the module  -  otherwise the mistake only surfaces mid-scenario,
as an `AttributeError` against a Steam that is by then already running. If both are
installed, drop the stub: `pip uninstall websocket`.

On COSMIC, both KD and this harness reach a game through the XWayland window behind
it, with python-xlib:

```
pip install python-xlib             # packaged as python3-xlib; a venv may not see it
```

It is a packaged dependency of KD, so an installed COSMIC session already has it  - 
but a virtualenv built without `--system-site-packages` does not, and everything
degrades quietly: every game window comes back as pid 0, `game process alive` fails
against a game that is plainly running, the cleanup has no process to close, and KD
cannot ask COSMIC to fullscreen a game that never asks for itself (see
`infrastructure/cosmic/wm/fullscreen.py`). `require.compositor_ready()` says so
before a run instead.

`tests_behav.sh` is the one entry point, in two commands. In one terminal, `prepare`
seeds a throwaway config, points KD at it with `KD_CONFIG_DIR`, and launches KD with
the test API on  -  leave it there; with no controller connected it holds off the
screen, showing nothing:

```
./tests_behav.sh prepare           # --seed by default; --empty for the onboarding flow
./tests_behav.sh prepare --display DP-1     # on a named screen, else where the system puts it
./tests_behav.sh prepare --installed        # the installed package instead of the repo
./tests_behav.sh prepare --theme glass   # in another theme than the default Simple
```

`--theme` is how the suite reaches what a theme does outside KD's own windows  - 
The Glass theme clones the windows under KD on GNOME and renames KD's layer surfaces to
`kasual-glass` on wlroots. Every run reports the theme the running KD's config chose.
What glass looks like (smoothness, black flashes) is beyond the harness: watch it.

`--installed` answers whether the package a user would get passes, not just the code
in the repo. KD then starts from `/usr/bin/kasual-desktop` and the seed's tiles launch
the apps under `/usr/share/kasual-desktop`; the repo supplies only the scenarios and
the harness. It is meant for a fresh system, so nothing checks where the extensions
came from (`tools/restore_packaged_extensions.sh` removes the copies the reinstall
tools leave behind). Every run states which Kasual Desktop it tested, its version and
where it runs from, on screen and in the event log. Which of the two that is, is read
from the running KD's own command line, so `run` takes no flag; testing the repo
also requires the GNOME Shell extension to be the repo's. The Firefox extension may be
the repo's or, failing that, the system's, and Mozilla's own build of Firefox (Linux Mint's)
gets the signed one: `web_kiosk` reports which one it drove.

The seed holds just the tiles the scenarios touch (plus YouTube), so they are
present whatever the machine's own catalog looks like, and KD's writes land in the
temp directory instead of your real config  -  `config_root()` honours `KD_CONFIG_DIR`
over `XDG_CONFIG_HOME`. The seed also marks KD's HUD setup card as seen, so no card
interrupts a run: the session deliberately does *not* carry `MANGOHUD`, since that
would load MangoHud into every app the scenarios launch (it aborts the bundled File
Browser), and each scenario arms the HUD for its own game instead. (The steps are
also runnable by hand: `prepare_config.py` prints the `export KD_CONFIG_DIR=…` line,
then `KD_TEST_API=1 ./kasual.sh`, or `kasual-desktop` for the package.)

Then, in another terminal, `run`  -  its arguments pass straight to `run.py`:

```
./tests_behav.sh run                # all but the ignored and skipped ones, one after another
./tests_behav.sh run steam_game     # just this one, ignored or not; a skipped one still skips
./tests_behav.sh run steam_game steam_game_cold
                                    # these, in this order, with a summary at the end
./tests_behav.sh run 'fake_game_*'  # every one the pattern matches; quote it from the shell
./tests_behav.sh run --shuffle      # in a random order; combines with names and patterns
./tests_behav.sh run --game w3      # the game scenarios play The Witcher 3, not Sheepy
./tests_behav.sh run --list         # what there is and what it needs; runs nothing
```

The scenarios run alphabetically, and that fixed order is the reference to run before a
release. `--shuffle` is for the ordinary runs: it brings out what one scenario leaves
behind for the next (the pointer's position, the tiles' configuration, remains of Steam)
and lets any of them be the first after logging in. It draws the order once the skipped
and ignored scenarios are left out, and prints it first as a `run.py` command to repeat
it with. After a failure repeat that order, then run the failed scenario alone.

The run's virtual pad is what brings KD up: it appears as a controller, KD's device
scan grabs it, and the Home view comes on screen. That is also the first thing the
run asserts.

Each scenario is a run of its own  -  its own pad, its own watcher, its own artifact  - 
so one that fails does not take the next one down with it; running them all ends
with a line per scenario, and a non-zero exit if any of them failed.

Output: `PASS/FAIL/WARN/INFO` steps on stdout, plus an artifact in
`artifacts/<scenario>-<date>.json` holding both the compositor's events and the
timeline of KD's own state  -  read them together; a failed stacking assertion is
only legible against what KD was doing at the time. On the way out, including after
a failure or a Ctrl+C, the run closes the game and Steam and lets KD minimize
itself, all **without asserting**: leaving an app cleanly is its own scenario, not
a coda to this one.

## Traps (every one of them cost a debugging session)

- A D-Bus slot **must not** be named `event`: it overrides `QObject.event()`, the
  very handler QtDBus delivers incoming calls through. The message arrives and is
  silently dropped.
- `QCoreApplication(sys.argv)` left unassigned is garbage-collected: the service
  name stays on the bus, the object path vanishes, and the watcher receives
  nothing  -  with no error anywhere.
- KWin 6.5 has no `workspace.stackingOrderChanged` (the signal is per-window). A
  JS error kills the whole script silently; the only trace is
  `journalctl --user -b | grep kwin_scripting`.
- `loadScript` answers `-1` as a **successful** reply when a script under that
  plugin name is still loaded after a crashed run  -  clear it with `qdbus6
  org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript behavioral_watcher`.
- A launcher is its own process and can outlive the game: killing the game's pid
  leaves it running, and next run it is still on screen, ready to be mistaken for
  a fresh one. `FakeGame` ends every process of the fake game, by its command line.

And six paid for by the walk through Steam's UI (`steam_game_via_bpm`), every one of them a
press that vanished:

- **Steam ignores the pad unless its own window has the keyboard focus.** A test run
  from a terminal leaves the focus in that terminal  -  but that is a fact about the rig,
  not about KD, and it is not papered over: the scenario asserts that Steam *got* the
  focus, and a KD that fails to hand it over fails the run. On GNOME the pointer counts
  too: Big Picture takes its focus from the pointer being over its window, so a desktop
  that hides an idle pointer over it (Mutter drops the pointer focus with it) leaves
  Steam deaf to the pad. The Kasual Helper extension therefore never hides the pointer
  while an X11 window holds the focus.
- **Big Picture answers the debugger while it is still logging in.** Its loading screens
  are pages like any other, and a press that lands on them is gone. The UI proper is
  told apart by weight: a handful of `.Focusable` elements against some two hundred.
- **The intro animation swallows the press that skips it**  -  and it plays on after the
  UI is up and answering. There is nothing to query, but the focus a press leaves behind
  tells: the first press is repeated while it moves nothing, for as long as the intro
  may still be playing (`SteamUI.step_past_the_intro`).
- **Steam's menus, popups and toasts are CEF pages of their own.** Reading the focus
  from "the Big Picture page" answers for a page that merely *had* it: a closed menu
  will happily report its last focused item forever. Ask `document.hasFocus()` which
  page holds it, and treat "nobody" as an answer rather than as a reason to guess.
- **Steam's desktop UI answers the debugger too, tiles and all.** A cold start may come
  up in it instead of Big Picture, and a count of focusables cannot tell the two apart.
  Big Picture's page is recognised by its user agent in the page URL
  (`useragent=Valve%20Steam%20Gamepad`; the desktop window says `Valve%20Steam%20Client`)
   -  the title is localised.
- **The CSS class names are per-build hashes** (`WYgDg9NyCcMIVuMyZ_NBC`). What survives
  Steam's updates is `.Focusable`, `.gpfocus` and the ARIA labels  -  the accessibility
  layer, not the styling one.

## Next steps

- **Tiles the run brings with it.** A scenario depends on the operator's catalog  -  a
  tile for `files`, for the game, for Steam  -  and on which copy of a bundled app that tile
  happens to launch. Half the preconditions below are that dependency, and one of them
  has already cost a debugging session. Give Kasual Desktop an `--apps-dir` and the run
  can supply its own `.desktop` files, pointing at the repo's own builds: the tile
  requirements disappear, and so does "is /usr/share current?". (Swapping
  `XDG_CONFIG_HOME` would do it without touching Kasual Desktop, but it takes the
  preferences with it.)
- MangoHud FPS as proof the game actually renders; today a fullscreen window is
  taken as proof enough.
- **Shader-processing progress, from the same channel `steam_game_via_bpm` reads.** Between the
  press of Play and the game's first frame the screen sits black for minutes, and a
  player cannot tell a shader rebuild from a hang. Steam knows which it is  -  it is in
  the DOM the scenario already talks to  -  so KD could say so. A test-only channel that
  turns out to answer a product question is worth following.
- A `pytest-bdd` (Gherkin) layer, once there are enough scenarios for the repeated
  parts to be obvious. The split into `scenarios/` and `harness/` is the groundwork:
  a scenario body is already a sequence of named steps over a `Session`, so the step
  definitions a feature file needs are the functions in `shell.py` and `game.py`,
  and the scenarios in `test_scenarios.md` would rewrite nearly 1:1:

  ```gherkin
  Scenario: launching Sheepy from its tile and recalling the Home Menu
    Given KD is on the Home view                       # KD introspection
    When I press A on the Sheepy tile                  # uinput
    Then a steam_app_1448600 toplevel goes fullscreen within 60 s  # watcher
    And the game renders >0 FPS for 5 s                # MangoHud
    When I hold Home for 1.2 s                         # uinput
    Then the Home Menu is above the game               # KD introspection
  ```

  What Gherkin buys is a scenario readable by someone who does not read Python; what
  it costs is a layer of indirection between a failure and the code that produced it.
  Worth paying once the suite is large enough that scenarios are read more often than
  they are written  -  not before.

- An optional screen capture for what only pixels can answer (see Layer 4 above).
