#!/bin/bash
set -euo pipefail

readonly SERVICE_URL="${1:-}"
readonly START_PAGE="data:text/html,<body bgcolor=black>"
readonly BROWSER_WINDOW_NAME="kasual-web"
readonly WINDOW_NAME="${KASUAL_DESKTOP_WINDOW_CLASS:-$BROWSER_WINDOW_NAME}"
readonly DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/kasual-desktop"
readonly PROFILE_DIR="$DATA_DIR/web-profiles/$WINDOW_NAME"
readonly PROFILE_SHARED_BY_EARLIER_VERSIONS="$DATA_DIR/vod-profile"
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

browser_takes_over_the_shared_profile() {
    if [[ "$WINDOW_NAME" == "$BROWSER_WINDOW_NAME" && -d "$PROFILE_SHARED_BY_EARLIER_VERSIONS" && ! -e "$PROFILE_DIR" ]]; then
        mkdir -p "$(dirname "$PROFILE_DIR")"
        mv "$PROFILE_SHARED_BY_EARLIER_VERSIONS" "$PROFILE_DIR"
    fi
}

browser_takes_over_the_shared_profile
mkdir -p "$PROFILE_DIR"
link_langpack

cat > "$PROFILE_DIR/user.js" <<'PREFS'
user_pref("intl.locale.requested", "");
user_pref("media.eme.enabled", true);
user_pref("media.gmp-widevinecdm.enabled", true);
user_pref("media.gmp-widevinecdm.visible", true);
user_pref("media.autoplay.default", 0);
user_pref("full-screen-api.warning.timeout", 0);
user_pref("browser.zoom.siteSpecific", false);
user_pref("signon.autofillForms.http", true);
user_pref("dom.webmidi.enabled", false);
user_pref("dom.webserial.enabled", false);
user_pref("ui.key.menuAccessKey", 0);
user_pref("extensions.autoDisableScopes", 0);
user_pref("extensions.startupScanScopes", 15);
user_pref("browser.sessionstore.resume_from_crash", false);
user_pref("toolkit.startup.max_resumed_crashes", -1);
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("startup.homepage_welcome_url", "");
user_pref("datareporting.policy.dataSubmissionPolicyBypassNotification", true);
user_pref("toolkit.telemetry.reportingpolicy.firstRun", false);
user_pref("browser.newtabpage.activity-stream.asrouter.providers.onboarding", "null");
user_pref("browser.newtabpage.activity-stream.asrouter.providers.cfr", "null");
user_pref("browser.newtabpage.activity-stream.asrouter.providers.messaging-experiments", "null");
PREFS

export KASUAL_DESKTOP_KIOSK=1
if [[ -n "$SERVICE_URL" ]]; then
    export KASUAL_DESKTOP_HOME_PAGE="$SERVICE_URL"
fi
exec setpriv --pdeathsig TERM firefox --no-remote --profile "$PROFILE_DIR" --name "$WINDOW_NAME" --kiosk "${SERVICE_URL:-$START_PAGE}"
