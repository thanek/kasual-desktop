#!/bin/bash
set -euo pipefail
die() { echo "switch-session: $*" >&2; exit 1; }
info() { echo "switch-session: $*"; }

usage() {
    cat >&2 <<'USAGE'
As root inside the VM: a graphical session (display manager autologin) for the given account.
  switch-session.sh ACCOUNT SESSION [SESSION...]   the first existing Wayland session wins
  switch-session.sh --restore                      restores the display manager configuration
USAGE
}

[[ $# -gt 0 ]] || { usage; exit 2; }
[[ $EUID -eq 0 ]] || die "run it through sudo"

ADMIN=${SUDO_USER:?run it through sudo from the admin account}
MARK=kd-autotest
dm=$(basename "$(readlink -f /etc/systemd/system/display-manager.service)" .service)

gdm_conf() {
    local c
    for c in /etc/gdm3/custom.conf /etc/gdm/custom.conf; do [[ -f $c ]] && { echo "$c"; return; }; done
    die "GDM custom.conf not found"
}

sddm_like_conf() { echo "/etc/$dm.conf.d/zz-$MARK.conf"; }

LIGHTDM_CONF=/etc/lightdm/lightdm.conf

back_up_once() { [[ -f $1.$MARK-orig ]] || cp -a "$1" "$1.$MARK-orig"; }

restore_backup() { [[ -f $1.$MARK-orig ]] && mv "$1.$MARK-orig" "$1"; return 0; }

set_ini_key() {
    local file=$1 section=$2 key=$3 value=$4
    awk -v s="[$section]" -v k="$key" -v v="$value" '
        function put() { if (!done) { print k "=" v; done = 1 } }
        $0 == s { print; insec = 1; next }
        /^\[/ { if (insec) put(); insec = 0 }
        insec && $0 ~ "^[#[:space:]]*" k "[[:space:]]*=" { put(); next }
        { print }
        END { if (insec) put(); else if (!done) { print s; put() } }
    ' "$file" > "$file.$MARK.tmp"
    cat "$file.$MARK.tmp" > "$file"
    rm -f "$file.$MARK.tmp"
}

restore() {
    case $dm in
        plasmalogin|sddm) rm -f "$(sddm_like_conf)" ;;
        gdm|gdm3) restore_backup "$(gdm_conf)" ;;
        lightdm) restore_backup "$LIGHTDM_CONF" ;;
    esac
    info "$dm configuration restored"
}

end_other_sessions() {
    local u uid left
    while IFS=: read -r u _ uid _; do
        (( uid >= 1000 && uid < 60000 )) || continue
        [[ $u == "$ADMIN" ]] && continue
        pgrep -u "$u" >/dev/null || continue
        info "ending the processes of $u"
        loginctl terminate-user "$u" 2>/dev/null || true
        for _ in $(seq 30); do pgrep -u "$u" >/dev/null || continue 2; sleep 1; done
        left=$(pgrep -u "$u" -a | head -5)
        info "processes of $u left, killing: $left"
        loginctl kill-user -s KILL "$u" 2>/dev/null || pkill -KILL -u "$u" || true
        sleep 2
    done < <(getent passwd)
}

seat_sessions() {
    loginctl show-seat seat0 -p Sessions --value 2>/dev/null
}

end_sessions_left_on_the_seat() {
    local sid
    for sid in $(seat_sessions); do
        info "ending session $sid left on the seat"
        loginctl terminate-session "$sid" 2>/dev/null || true
    done
    for _ in $(seq 30); do [[ -z $(seat_sessions) ]] && return; sleep 1; done
    info "sessions still on the seat: $(seat_sessions)"
}

pick_session() {
    local s
    for s in "$@"; do
        [[ -f /usr/share/wayland-sessions/$s.desktop ]] && { echo "$s"; return; }
    done
    die "none of the sessions ($*) exists in /usr/share/wayland-sessions"
}

configure_autologin() {
    local user=$1 session=$2 uid
    case $dm in
        plasmalogin|sddm)
            install -d -m 0755 "$(dirname "$(sddm_like_conf)")"
            printf '[Autologin]\nUser=%s\nSession=%s.desktop\nRelogin=false\n' "$user" "$session" > "$(sddm_like_conf)"
            ;;
        gdm|gdm3)
            local c; c=$(gdm_conf)
            back_up_once "$c"
            set_ini_key "$c" daemon AutomaticLoginEnable true
            set_ini_key "$c" daemon AutomaticLogin "$user"
            uid=$(id -u "$user")
            busctl call org.freedesktop.Accounts "/org/freedesktop/Accounts/User$uid" \
                org.freedesktop.Accounts.User SetSession s "$session"
            busctl call org.freedesktop.Accounts "/org/freedesktop/Accounts/User$uid" \
                org.freedesktop.Accounts.User SetSessionType s wayland
            ;;
        lightdm)
            back_up_once "$LIGHTDM_CONF"
            set_ini_key "$LIGHTDM_CONF" 'Seat:*' autologin-user "$user"
            set_ini_key "$LIGHTDM_CONF" 'Seat:*' autologin-session "$session"
            set_ini_key "$LIGHTDM_CONF" 'Seat:*' autologin-user-timeout 0
            ;;
        *) die "unsupported display manager: $dm" ;;
    esac
}

graphical_session_of() {
    local sid
    for sid in $(loginctl show-user "$1" -p Sessions --value 2>/dev/null); do
        [[ $(loginctl show-session "$sid" -p Class --value) == user ]] || continue
        [[ $(loginctl show-session "$sid" -p Type --value) == wayland ]] || continue
        [[ $(loginctl show-session "$sid" -p State --value) == active ]] || continue
        echo "$sid"; return 0
    done
    return 1
}

if [[ ${1:-} == --restore ]]; then
    restore
    exit 0
fi

user=$1; shift
[[ $# -gt 0 ]] || die "no session given"
getent passwd "$user" >/dev/null || die "no account $user"
session=$(pick_session "$@")

info "$dm: autologin $user, session $session"
end_other_sessions
configure_autologin "$user" "$session"
systemctl stop display-manager.service
end_sessions_left_on_the_seat
systemctl reset-failed "$dm.service" 2>/dev/null || true
systemctl start display-manager.service

for _ in $(seq 120); do
    if sid=$(graphical_session_of "$user"); then
        info "session $sid ($session) of $user is active"
        exit 0
    fi
    sleep 1
done
die "$user got no graphical session within 120 s"
