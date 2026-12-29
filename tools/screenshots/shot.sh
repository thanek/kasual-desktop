#!/bin/bash
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
WORK="${KD_SHOTS_DIR:-$REPO/build/screenshots}"

NAME="$1"
PREFS="${2:-"{}"}"
STEPS="${3:-}"
WALLPAPER="${4:-file:///usr/share/backgrounds/gnome/blobs-d.svg}"

lend_game_libraries() {
    local path
    for path in .local/share/Steam .config/heroic .local/share/lutris .cache/lutris; do
        [ -e "$HOME/$path" ] || continue
        mkdir -p "$WORK/home/$(dirname "$path")"
        ln -sfn "$HOME/$path" "$WORK/home/$path"
    done
}

show_every_hud_reading() {
    mkdir -p "$WORK/home/.config/MangoHud"
    cat > "$WORK/home/.config/MangoHud/MangoHud.conf" <<EOF
preset=3
fps_limit=60
font_size=24
round_corners=10
background_alpha=0.6
EOF
    cat > "$WORK/home/.config/MangoHud/presets.conf" <<EOF
[preset 3]
table_columns=3
gpu_stats
gpu_core_clock
gpu_temp
gpu_power
vram
cpu_stats
cpu_mhz
cpu_temp
ram
fps
frame_timing
EOF
}

users_icon_theme() {
    gsettings get org.gnome.desktop.interface icon-theme 2>/dev/null | tr -d "'" || echo Adwaita
}

refuse_beside_a_running_desktop() {
    gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
        --method org.freedesktop.DBus.NameHasOwner org.consoledesktop.KasualDesktop 2>/dev/null \
        | grep -q true || return 0
    echo "Kasual Desktop is running: quit it first, or it takes the virtual gamepad" \
         "and gets the screenshot's button presses." >&2
    exit 1
}

refuse_beside_a_running_desktop
mkdir -p "$WORK/logs" "$WORK/out" "$WORK/home"
lend_game_libraries
show_every_hud_reading
export ICON_THEME="${ICON_THEME:-$(users_icon_theme)}"
rm -rf "$WORK/cfg-$NAME"
python3 "$HERE/make_config.py" "$WORK/cfg-$NAME" "$PREFS" >/dev/null || exit 1

KD_SHOTS_DIR="$WORK" PAD="${PAD:-XBOX_360}" WALLPAPER="$WALLPAPER" \
    timeout 150 bwrap --dev-bind / / --tmpfs "/run/user/$(id -u)" --die-with-parent \
    dbus-run-session -- bash "$HERE/sandbox.sh" "$WORK/cfg-$NAME" "$WORK/out/$NAME.png" "$STEPS" \
    >"$WORK/logs/sandbox.log" 2>&1

if [ -s "$WORK/out/$NAME.png" ]; then
    echo "$WORK/out/$NAME.png"
else
    echo "no screenshot for $NAME; see $WORK/logs/" >&2
    exit 1
fi
