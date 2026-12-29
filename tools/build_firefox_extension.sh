#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"/..

readonly SUBMIT_URL="https://addons.mozilla.org/pl/developers/addons"

packed="$(python3 packaging/firefox-extension/build_xpi.py "$@")"
{ read -r xpi; read -r sources; } <<<"$packed"

echo "Rozszerzenie: $xpi"
echo "Źródła:       $sources"
echo "Wysyłka:      $SUBMIT_URL"
