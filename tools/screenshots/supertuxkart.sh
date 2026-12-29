#!/bin/bash
set -eu
export SUPERTUXKART_DATADIR="$SUPERTUXKART" SUPERTUXKART_ASSETS_DIR="$SUPERTUXKART/data/"
export SDL_VIDEODRIVER=wayland LD_LIBRARY_PATH="$SUPERTUXKART/lib" LD_PRELOAD=/usr/lib64/libSDL2-2.0.so.0
cd "$SUPERTUXKART"
exec mangohud bin/supertuxkart --render-driver=gl --fullscreen --screensize=1920x1080 --track=black_forest \
    --kart=tux --numkarts=8 --difficulty=1 --profile-laps=5
