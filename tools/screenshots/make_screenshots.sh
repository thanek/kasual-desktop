#!/bin/bash
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
DOC="$REPO/doc/screenshots"
GNOME=file:///usr/share/backgrounds/gnome
PICTURE="${PALETTE_PICTURE:-/usr/share/backgrounds/gnome/drool-d.svg}"

shoot() {
    "$HERE/shot.sh" "$@"
}

publish() {
    local name="$1" png
    png="$(shoot "$@")" || return 1
    mkdir -p "$DOC/thumbs"
    magick "$png" -strip -quality 92 "$DOC/$name.jpg"
    magick "$png" -strip -resize 640x -quality 88 "$DOC/thumbs/$name.jpg"
    echo "$DOC/$name.jpg"
}

if [ -n "${SUPERTUXKART:-}" ]; then
    publish home-over-game '{"theme":"glass"}' 'confirm,w9,home' "$GNOME/amber-d.jxl"
    unset SUPERTUXKART
else
    echo "SUPERTUXKART is not set: home-over-game stays as it was" >&2
fi
APP="nautilus /usr/share/backgrounds/gnome" \
    publish home-over-window '{"theme":"glass"}' 'hide,w2,app,w6,home,w2' "$GNOME/amber-d.jxl"
publish apple-tv '{"theme":"glass"}' \
    'right,right,right,right,right,confirm,w30,down,w3' "$GNOME/amber-d.jxl"
publish glass-system '{"theme":"glass","wallpaper":"system"}' \
    'right,right,right,north,w1' "$GNOME/amber-d.jxl"
publish simple-drifting '{"theme":"simple","wallpaper":"animated","wallpaper_animation":"drifting_lights","roundness":0,"interface_size":"compact"}' \
    'up,north,w1' "$GNOME/blobs-d.svg"
PAD=DUALSHOCK_4 publish system-waves '{"theme":"system","wallpaper":"animated","wallpaper_animation":"light_waves","interface_size":"large"}' \
    'down,rand6' "$GNOME/glass-chip-d.jxl"
publish glass-nebula '{"theme":"glass","wallpaper":"animated","wallpaper_animation":"nebula","font":"outfit"}' \
    'down,rand6,north,w1' "$GNOME/tubes-d.jxl"
publish glass-library "{\"theme\":\"glass\",\"wallpaper\":\"animated\",\"wallpaper_animation\":\"light_waves\",\"_palette_picture\":\"$PICTURE\"}" \
    'down,rand6' "$GNOME/glass-chip-d.jxl"
publish glass-config "{\"theme\":\"glass\",\"wallpaper\":\"animated\",\"wallpaper_animation\":\"drifting_lights\",\"_palette_picture\":\"$PICTURE\"}" \
    'up,left,left,left,confirm,w2,down,down,w1' "$GNOME/blobs-d.svg"
