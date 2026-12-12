#!/bin/bash
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
WORK="$KD_SHOTS_DIR"
CONFIG="$1"
OUT="$2"
STEPS="${3:-}"
EXTENSION=kasual-helper@consoledesktop.org
SHELL_DATA="$WORK/shell-data"

export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export GSETTINGS_BACKEND=keyfile
export HOME="$WORK/home"

install_extension_from_repo() {
    mkdir -p "$SHELL_DATA/gnome-shell/extensions"
    ln -sfn "$REPO/packaging/gnome-extension/$EXTENSION" "$SHELL_DATA/gnome-shell/extensions/$EXTENSION"
}

write_session_settings() {
    mkdir -p "$HOME/.config/glib-2.0/settings"
    cat > "$HOME/.config/glib-2.0/settings/keyfile" <<EOF
[org/gnome/shell]
enabled-extensions=['$EXTENSION']
disable-user-extensions=false
welcome-dialog-last-shown-version='999'

[org/gnome/desktop/background]
picture-uri='$WALLPAPER'
picture-uri-dark='$WALLPAPER'

[org/gnome/desktop/interface]
color-scheme='prefer-dark'
icon-theme='$ICON_THEME'
EOF
}

start_headless_shell() {
    XDG_DATA_HOME="$SHELL_DATA" gnome-shell --headless --virtual-monitor 1920x1080 --unsafe-mode \
        --wayland-display=kdshot > "$WORK/logs/shell.log" 2>&1 &
    SHELL_PID=$!
    for _ in $(seq 50); do
        [ -S "$XDG_RUNTIME_DIR/kdshot" ] && break
        sleep 0.2
    done
    sleep 3
}

install_extension_from_repo
write_session_settings
start_headless_shell

export WAYLAND_DISPLAY=kdshot QT_QPA_PLATFORM=wayland KD_CONFIG_DIR="$CONFIG"
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8 LANGUAGE=en
unset DISPLAY
python3 "$HERE/drive.py" "$OUT" "$STEPS"

kill "$SHELL_PID"
wait
