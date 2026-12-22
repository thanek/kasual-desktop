#!/bin/bash
set -euo pipefail
die() { echo "in-session: $*" >&2; exit 1; }
info() { echo "in-session: $*" >&2; }

usage() {
    cat >&2 <<'USAGE'
As a test account inside the VM (over ssh): commands in the environment of its Wayland session.
  in-session.sh wait-session SETTLE_S READY_S  waits for the session and its readiness signal (up to READY_S), then SETTLE_S seconds
  in-session.sh prepare [ARGS]                 tests_behav.sh prepare --installed (blocks, as in the first terminal)
  in-session.sh wait-kd TIMEOUT_S              waits until KD with the test API is on D-Bus
  in-session.sh run [ARGS]                     tests_behav.sh run (as in the second terminal)
  in-session.sh stop                           stops run, prepare (KD) and Steam
USAGE
}

KD_BUS=org.consoledesktop.KasualDesktop
INSTALLED_KD=/usr/share/kasual-desktop
SOURCES=$(readlink -f "$(dirname "$(readlink -f "$0")")/../../..")
PREPARE_PGID=${XDG_RUNTIME_DIR:-/run/user/$UID}/kd-autotest-prepare.pgid
PER_PROCESS='^(PWD|OLDPWD|SHLVL|_|INVOCATION_ID|JOURNAL_STREAM|MANAGERPID|MANAGERPIDFDID|SYSTEMD_EXEC_PID|NOTIFY_SOCKET|LISTEN_[A-Z]+|DESKTOP_STARTUP_ID|XDG_ACTIVATION_TOKEN|TERM|SSH_[A-Z_]+|MEMORY_PRESSURE_[A-Z]+|DBUS_STARTER_[A-Z_]+|WAYLAND_SOCKET)='
FOREIGN='^(LD_PRELOAD|LD_LIBRARY_PATH|STEAM_RUNTIME|SteamAppId|MANGOHUD|KD_[A-Z_]+)='

RICHNESS='^(DISPLAY|XDG_CURRENT_DESKTOP|XDG_SESSION_TYPE|SWAYSOCK|HYPRLAND_INSTANCE_SIGNATURE)='

session_process() {
    local pid env score best="" best_score=-1
    for pid in $(pgrep -u "$UID" | sort -n); do
        [[ $pid == "$$" ]] && continue
        env=$(tr '\0' '\n' 2>/dev/null < "/proc/$pid/environ") || continue
        grep -q '^WAYLAND_DISPLAY=' <<<"$env" || continue
        grep -q '^DBUS_SESSION_BUS_ADDRESS=' <<<"$env" || continue
        grep -qE "$FOREIGN" <<<"$env" && continue
        score=$(grep -cE "$RICHNESS" <<<"$env" || true)
        (( score > best_score )) && { best=$pid; best_score=$score; }
    done
    [[ -n $best ]] && echo "$best"
}

session_env() {
    local pid session python_path
    pid=$(session_process) || die "account $(id -un) has no Wayland session"
    info "session environment from process $pid ($(cat "/proc/$pid/comm"))"
    session=$(tr '\0' '\n' < "/proc/$pid/environ" | grep -vE "$PER_PROCESS" | grep -vE "$FOREIGN")
    python_path=$(sed -n 's/^PYTHONPATH=//p' <<<"$session")
    grep -v '^PYTHONPATH=' <<<"$session"
    echo "PYTHONPATH=${python_path:+$python_path:}$INSTALLED_KD/src:$INSTALLED_KD/lib"
    echo PYTHONUNBUFFERED=1
}

in_session() {
    local vars=()
    mapfile -t vars < <(session_env)
    exec env -i "${vars[@]}" "$@"
}

wait_session() {
    local settle=${1:-3} ready_timeout=${2:-60} vars=() started=$SECONDS
    for _ in $(seq 120); do
        session_process >/dev/null && break
        sleep 1
    done
    session_process >/dev/null || die "the Wayland session of $(id -un) did not come up within 120 s"
    mapfile -t vars < <(session_env 2>/dev/null)
    for _ in $(seq "$ready_timeout"); do
        if env -i "${vars[@]}" bash -c "$(declare -f session_ready); session_ready"; then
            info "session ready after $((SECONDS - started)) s"
            sleep "$settle"
            return 0
        fi
        sleep 1
    done
    info "no session readiness signal after $ready_timeout s, going on"
}

session_ready() {
    case ${XDG_CURRENT_DESKTOP:-} in
        *GNOME*)
            busctl --user call org.consoledesktop.GnomeHelper /org/consoledesktop/GnomeHelper \
                org.consoledesktop.GnomeHelper Ping >/dev/null 2>&1 ;;
        *KDE*)
            systemctl --user is-active --quiet graphical-session.target \
                && busctl --user status org.kde.plasmashell >/dev/null 2>&1 ;;
        *sway*|*Sway*)
            swaymsg -t get_version >/dev/null 2>&1 ;;
        *Hyprland*)
            hyprctl version >/dev/null 2>&1 ;;
        *Cinnamon*)
            busctl --user status org.Cinnamon >/dev/null 2>&1 ;;
        *)
            systemctl --user is-active --quiet graphical-session.target ;;
    esac
}

wait_kd() {
    local timeout=${1:-120} vars=()
    mapfile -t vars < <(session_env 2>/dev/null)
    for _ in $(seq "$timeout"); do
        env -i "${vars[@]}" busctl --user status "$KD_BUS" >/dev/null 2>&1 && return 0
        sleep 1
    done
    die "KD did not show up on D-Bus ($KD_BUS) within $timeout s"
}

stop_group() {
    local pgid=$1
    kill -TERM -- "-$pgid" 2>/dev/null || return 0
    for _ in $(seq 20); do kill -0 -- "-$pgid" 2>/dev/null || return 0; sleep 1; done
    kill -KILL -- "-$pgid" 2>/dev/null || true
}

stop_all() {
    pkill -INT -u "$UID" -f 'tests/behavioral/run.py' && sleep 10 || true
    pkill -KILL -u "$UID" -f 'tests/behavioral/run.py' || true
    [[ -f $PREPARE_PGID ]] && { stop_group "$(cat "$PREPARE_PGID")"; rm -f "$PREPARE_PGID"; }
    if pgrep -u "$UID" -f '(ubuntu12_32|steamrt64)/steam( |$)' >/dev/null; then
        info "closing Steam"
        local vars=(); mapfile -t vars < <(session_env 2>/dev/null)
        timeout 60 env -i "${vars[@]}" steam -shutdown >/dev/null 2>&1 || true
        for _ in $(seq 30); do pgrep -u "$UID" -f '(ubuntu12_32|steamrt64)/steam( |$)' >/dev/null || break; sleep 1; done
    fi
}

cmd=${1:-}; shift || true
case $cmd in
    wait-session) wait_session "$@" ;;
    prepare)
        ps -o pgid= -p $$ | tr -d ' ' > "$PREPARE_PGID"
        in_session bash "$SOURCES/tests_behav.sh" prepare --installed "$@"
        ;;
    wait-kd) wait_kd "$@" ;;
    run) in_session bash "$SOURCES/tests_behav.sh" run "$@" ;;
    stop) stop_all ;;
    *) usage; exit 2 ;;
esac
