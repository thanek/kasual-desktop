#!/bin/bash
set -euo pipefail

readonly APP_DIR="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
readonly SERVICE_URL="${1:-}"
readonly START_PAGE="data:text/html,<body bgcolor=black>"
readonly BROWSER_WINDOW_NAME="kasual-web"
readonly YOUTUBE_FOR_TVS="https://www.youtube.com/tv"
readonly WINDOW_NAME="${KASUAL_DESKTOP_WINDOW_CLASS:-$BROWSER_WINDOW_NAME}"
readonly DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/kasual-desktop"
readonly PROFILE_DIR="$DATA_DIR/web-profiles/$WINDOW_NAME"
readonly PROFILE_SHARED_BY_EARLIER_VERSIONS="$DATA_DIR/vod-profile"
readonly PAD_EXTENSION="${KASUAL_DESKTOP_PAD_EXTENSION:-}"
readonly PAD_EXTENSION_IN_PROFILE="$PROFILE_DIR/extensions/kasual-pad@consoledesktop.org.xpi"
readonly LANGPACK_DIRS=(/usr/lib64/firefox/langpacks /usr/lib/firefox/langpacks)

system_locale() {
    local locale="${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}"
    locale="${locale%%.*}"
    echo "${locale/_/-}"
}

link_langpack() {
    local extensions_dir="$PROFILE_DIR/extensions"
    local locale dir language langpack
    locale="$(system_locale)"
    mkdir -p "$extensions_dir"
    rm -f "$extensions_dir"/langpack-*@firefox.mozilla.org.xpi
    for dir in "${LANGPACK_DIRS[@]}"; do
        for language in "$locale" "${locale%%-*}"; do
            langpack="langpack-${language}@firefox.mozilla.org.xpi"
            if [[ -n "$language" && -f "$dir/$langpack" ]]; then
                ln -s "$(readlink -f "$dir/$langpack")" "$extensions_dir/$langpack"
                return
            fi
        done
    done
}

only_a_firefox_that_needs_it_gets_the_signed_extension() {
    if [[ -z "$PAD_EXTENSION" ]]; then
        rm -f "$PAD_EXTENSION_IN_PROFILE"
    elif ! cmp -s "$PAD_EXTENSION" "$PAD_EXTENSION_IN_PROFILE"; then
        cp "$PAD_EXTENSION" "$PAD_EXTENSION_IN_PROFILE"
    fi
}

browser_takes_over_the_shared_profile() {
    if [[ "$WINDOW_NAME" == "$BROWSER_WINDOW_NAME" && -d "$PROFILE_SHARED_BY_EARLIER_VERSIONS" && ! -e "$PROFILE_DIR" ]]; then
        mkdir -p "$(dirname "$PROFILE_DIR")"
        mv "$PROFILE_SHARED_BY_EARLIER_VERSIONS" "$PROFILE_DIR"
    fi
}

browser_takes_over_the_shared_profile
mkdir -p "$PROFILE_DIR"
link_langpack
only_a_firefox_that_needs_it_gets_the_signed_extension

cp "$APP_DIR/user.js" "$PROFILE_DIR/user.js"
mkdir -p "$PROFILE_DIR/chrome"
cp "$APP_DIR/userChrome.css" "$PROFILE_DIR/chrome/userChrome.css"
if [[ "$SERVICE_URL" == "$YOUTUBE_FOR_TVS" ]]; then
    cat "$APP_DIR/as_a_tv.js" >> "$PROFILE_DIR/user.js"
fi

export KASUAL_DESKTOP_KIOSK=1
if [[ -n "$SERVICE_URL" ]]; then
    export KASUAL_DESKTOP_HOME_PAGE="$SERVICE_URL"
fi
exec setpriv --pdeathsig TERM firefox --no-remote --profile "$PROFILE_DIR" --name "$WINDOW_NAME" --kiosk "${SERVICE_URL:-$START_PAGE}"
