#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"/..

TREE="$(mktemp -d)"
readonly TREE
trap 'rm -rf "$TREE"' EXIT

make --silent firefox-extension
make --silent firefox-extension-tree DESTDIR="$TREE"

for extension in "$TREE"/usr/share/mozilla/extensions/*/*/; do
    target="/${extension#"$TREE"/}"
    sudo mkdir -p "$target"
    sudo rsync -a --delete --chown=root:root --chmod=D755,F644 "$extension" "$target"
    echo "Rozszerzenie zainstalowane w $target."
done

for host in "$TREE"/usr/lib*/mozilla/native-messaging-hosts/*.json; do
    sed "s|/usr/share/kasual-desktop|$PWD|" "$host" | sudo install -Dm644 /dev/stdin "/${host#"$TREE"/}"
done
echo "Host native messaging wskazuje na $PWD/apps/web/kasual_desktop_bridge.py."

if pgrep -f -- "--name kasual-web" >/dev/null; then
    echo "Kiosk WWW działa i ma starą wersję: zamknij go, uruchom ten skrypt ponownie i otwórz kafel." >&2
    exit 0
fi

for cache in "${XDG_DATA_HOME:-$HOME/.local/share}"/kasual-desktop/web-profiles/*/startupCache; do
    [ -d "$cache" ] || continue
    rm -rf "$cache"
    echo "Wyczyszczony cache rozszerzeń: $cache."
done
