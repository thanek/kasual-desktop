# Performance overlay (HUD)

Over a running **game**, the Home menu (opened with the Home button) offers a
**Performance overlay** slider, stepped with ◄ / ►: **Off → 1 → 2 → 3 → 4**, the
same scale as SteamOS's Performance Overlay Level. The change applies live and
the menu stays open, so you can watch the overlay change behind it. The backend
differs per platform:

| | Linux | Windows |
|---|---|---|
| Overlay | [MangoHud](https://github.com/flightlessmango/MangoHud) | [RivaTuner Statistics Server](https://www.guru3d.com/page/rivatuner-rtss-overlay/) (MSI Afterburner) |
| Mechanism | edits `no_display` and `preset=` in `MangoHud.conf` | flips RTSS's runtime OSD-visible flag |
| Levels | Off, MangoHud presets 1–4 | Off, 1 (RTSS has no detail levels) |
| Gated on | the config file existing, and the layer being loaded in the game | RTSS running |

## When the slider appears

Only over a **game** - never on the bare desktop or over ordinary apps - and only
over a game the overlay is actually loaded into. On Linux that means the game's
own process carries `MANGOHUD=1`: a game started without it renders no overlay
whatever the config file says, so a toggle over it would flip a state nothing on
screen reads. How a foreground is recognised as a game differs per platform:

- **Linux** - three signals, any one of which is sufficient:
  1. **Tile category** - the tile declares **`Categories=Game`** in its `.desktop`
     file. This is the reliable one, and the only one for a native game started
     straight from its own tile.
  2. **Launcher ancestry** - the process descends from a known launcher/runtime
     (**Steam, Heroic, Lutris, Gamescope, Wine/Proton, Bottles**). Covers games
     started from a launcher tile, which run in their own window under it.
  3. **Translation layer** - the process has mapped DXVK, VKD3D-Proton or Wine
     Vulkan, i.e. it is a Windows title running under Wine/Proton.

  The plain 3D loaders (`libvulkan`, `libGL`) are deliberately **not** a signal:
  Qt, Chromium and Mesa map them in ordinary apps - a video player or a web view
  would otherwise be taken for a game.

- **Windows** - **RTSS itself is the authority**: the toggle appears when RTSS is
  actively rendering its OSD into the foreground process (i.e. a hooked 3D app).
  No launcher list or `Categories=Game` is needed - if RTSS is drawing on the
  game, Kasual Desktop offers the toggle.

## Linux - MangoHud

**Requirements**

The **MangoHud** tab of Kasual Desktop's settings checks all of this and says
what is missing, with the commands that fix it.

- **MangoHud installed** - the Vulkan/OpenGL overlay (v0.8.x recommended). The
  apt package is often too old; building from source may be necessary.
- **A MangoHud config file at `~/.config/MangoHud/MangoHud.conf`.** Its presence
  gates the whole feature - with no file, the toggle never appears (an empty
  file is enough). This is the file Kasual Desktop edits to show/hide the HUD.
- **MangoHud actually injected into your games** - Kasual Desktop does this for
  you. Any tile declaring **`Categories=Game`** is launched with `MANGOHUD=1` (the
  variable MangoHud's implicit Vulkan layer gates itself on), and a launcher tile
  passes it down to every game it starts. Only game tiles get it, or an ordinary
  Vulkan app would get the HUD too; a tile's own `X-Kasual-Env` overrides it
  (`X-Kasual-Env=MANGOHUD=0` opts one tile out).

  A launcher already running *outside* Kasual Desktop (Steam from your session's
  autostart) never sees that variable, and its games inherit its environment  - 
  including a launcher started by Kasual Desktop earlier and left running, since
  a `steam://rungameid/…` tile then only hands the request to that client, which
  starts the game itself. The fix that costs nothing is to **let Kasual Desktop
  start the launcher**: close Steam and open it from its tile (or pick a game tile
  with Steam closed), and every game that client starts carries the HUD. Kasual
  Desktop says so itself, once, on a machine with MangoHud configured but no
  `MANGOHUD` in its session - the toggle is missing over exactly those games
  otherwise.

  > Setting `MANGOHUD=1` session-wide in `~/.config/environment.d/` also works, and
  > is blunter than it looks: MangoHud then loads into **every** Vulkan application
  > the session starts, games or not. It runs its own sampling threads inside each
  > one, and a fault in them takes the host application with it - MangoHud
  > 0.8.3-rc1 aborts the bundled File Browser this way, from its NVIDIA sampler,
  > and any other Vulkan application on that stack is fair game. Prefer the
  > per-launcher route above.
  >
  > A `blacklist` entry in `MangoHud.conf` does **not** buy those applications
  > out: MangoHud starts its NVIDIA sampler thread before it consults the
  > blacklist, so the layer unwinds with the sampler already running and the
  > application dies on the same path. Entries do work for applications with no
  > Vulkan path (`gnome-calculator` survives), which makes the setting look
  > effective when it is not.
  >
  > **To undo it**, delete the file - the command in the **MangoHud** tab of
  > Kasual Desktop's settings writes
  > `~/.config/environment.d/50-kasual-mangohud.conf` - and run `systemctl --user
  > daemon-reload`. Logging out is not enough on its own: the user manager
  > survives a logout while any other session of yours is open (a tty counts), and
  > a manager that keeps running never re-reads `environment.d`. Nor does
  > `systemctl --user unset-environment MANGOHUD`, which exits 0 without touching
  > the block the generators own. Processes already running keep the environment
  > they started with in every case, so restart your launcher afterwards.

  Note: `MANGOHUD=1` alone only injects into **Vulkan** apps; OpenGL games need
  the `mangohud` wrapper (`LD_PRELOAD`) - e.g. `mangohud %command%` in a game's
  Steam launch options, or the Heroic/Lutris "MangoHud" wrapper toggle.

**How the levels work** - **Off** uncomments (or appends) a `no_display` line in
`~/.config/MangoHud/MangoHud.conf`; levels **1–4** comment it out and write
`preset=N`, MangoHud's built-in presets: 1 FPS only, 2 horizontal bar, 3
extended, 4 detailed. MangoHud watches this file (via `inotify`) and reloads it,
preset included, on every change, so the HUD changes **immediately** - on
already-running games as well as newly-launched ones. A config with no `preset=`
line (MangoHud's default, your own layout) reads as level 4 until you move the
slider.

**What each level shows is up to you, not Kasual Desktop.** Kasual Desktop only
picks the preset number; the preset's contents come from MangoHud, either its
built-in presets or your own `~/.config/MangoHud/presets.conf`, which replaces a
built-in preset with the same number. Then MangoHud applies every option in
`MangoHud.conf` **on top of** that preset, so your own lines always win.

That is why a `MangoHud.conf` saved by GOverlay mangles the levels. GOverlay's
own presets ("FPS only", "Basic horizontal", …) are not MangoHud presets: each
writes a full set of display options into `MangoHud.conf`. Those options then
apply to every level. Preset 1 sets `fps_only` and `width=40`, and all the
metrics re-enabled by the config get squeezed into that narrow box. Preset 2's horizontal bar
gets the config's `table_columns=3` and its extra metrics on top. Levels 3–4
look fine only because the config already shows almost everything.

For levels that differ the way SteamOS's do:

1. **Keep only styling and behaviour in `MangoHud.conf`:** position, font,
   colours, thresholds (`*_load_change`, `*_value`, `fps_color_change`), key
   bindings, FPS limit, logging, `blacklist`, `gpu_list`. Remove everything that
   adds an item or shapes the layout: `fps`, `frame_timing`, `gpu_stats`,
   `cpu_stats`, `vram`, `ram`, `battery`, `*_temp`, `*_power`, `*_clock`/`cpu_mhz`,
   `engine_version`, `horizontal`, `table_columns`, `hud_compact`, `full`,
   `fps_only`.
2. **Optionally, define the four levels yourself** in
   `~/.config/MangoHud/presets.conf`. MangoHud turns `fps`, `frame_timing`,
   `cpu_stats` and `gpu_stats` on unless told otherwise, so a preset that should
   not show them says `=0` explicitly. For example:

   ```ini
   [preset 1]
   legacy_layout=0
   cpu_stats=0
   gpu_stats=0
   frame_timing=0
   frametime=0
   fps
   fps_only

   [preset 2]
   legacy_layout=0
   horizontal
   hud_no_margin
   table_columns=20
   frame_timing=0
   frametime=0
   fps
   cpu_stats
   gpu_stats
   ram
   vram
   battery

   [preset 3]
   legacy_layout=0
   table_columns=3
   fps
   frame_timing
   cpu_stats
   cpu_temp
   cpu_power
   gpu_stats
   gpu_temp
   gpu_power
   ram
   vram
   battery

   [preset 4]
   legacy_layout=0
   table_columns=3
   fps
   frame_timing
   cpu_stats
   cpu_temp
   cpu_power
   cpu_mhz
   core_load
   gpu_name
   gpu_stats
   gpu_temp
   gpu_junction_temp
   gpu_power
   gpu_core_clock
   gpu_mem_clock
   gpu_fan
   throttling_status
   ram
   vram
   swap
   procmem
   io_read
   io_write
   battery
   engine_version
   vulkan_driver
   ```

Saving from GOverlay again writes the display options back into
`MangoHud.conf`. Remove them after each save.

> **Caveat:** a per-game **FPS limit set in Steam** injects
> `MANGOHUD_CONFIG=...,no_display=1`. MangoHud re-applies `MANGOHUD_CONFIG` on
> each reload (it takes precedence over the file), so that override re-wins and
> can keep the HUD hidden regardless of this toggle.

## Windows - RivaTuner Statistics Server

**Requirements**

- **RTSS running.** It ships with (and is usually launched by) **MSI
  Afterburner**, which drives the OSD through RTSS. RTSS not running → the toggle
  never appears.
- **The OSD configured to show in your games** as you normally would in
  Afterburner/RTSS (monitoring graphs in the On-Screen Display).
- **No administrator rights required.**

**How toggling works** - Kasual Desktop calls the `SetFlags` export of RTSS's
`RTSSHooks64.dll` to read and flip the runtime *OSD-visible* flag - the exact
mechanism RTSS's own "Show On-Screen Display On/Off" hotkeys use. The change is
applied live to running games, needs no elevation, and writes no files. It
toggles the *runtime* visibility (like pressing the OSD hotkey) rather than any
persistent profile setting, which is exactly what an in-game toggle wants.
