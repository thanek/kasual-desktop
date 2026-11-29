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
echo "Host native messaging wskazuje na $PWD/apps/vod/kasual_desktop_bridge.py."

if pgrep -f -- "--name kasual-vod" >/dev/null; then
    echo "Kiosk VOD działa i ma starą wersję: zamknij go i uruchom kafel ponownie." >&2
fi
