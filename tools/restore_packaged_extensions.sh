#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob
export LC_ALL=C

readonly GNOME_UUID=kasual-helper@consoledesktop.org
readonly GNOME_LOCAL_COPY="${XDG_DATA_HOME:-$HOME/.local/share}"/gnome-shell/extensions/"$GNOME_UUID"
readonly GNOME_PACKAGED_COPY=/usr/share/gnome-shell/extensions/"$GNOME_UUID"
readonly FIREFOX_EXTENSION=kasual-pad@consoledesktop.org
readonly FIREFOX_NATIVE_HOST=org.consoledesktop.kasual_desktop.json

package_manager() {
    local manager
    for manager in rpm dpkg pacman; do
        if command -v "$manager" >/dev/null; then
            echo "$manager"
            return
        fi
    done
    echo "Nie znaleziono rpm, dpkg ani pacmana." >&2
    exit 1
}

owning_package() {
    case "$(package_manager)" in
        rpm) rpm -qf --qf '%{NAME}\n' "$1" 2>/dev/null ;;
        dpkg) dpkg -S "$1" 2>/dev/null | cut -d: -f1 | tr -d ' ' | tr , '\n' ;;
        pacman) pacman -Qqo "$1" 2>/dev/null ;;
    esac
}

modified_files_of() {
    case "$(package_manager)" in
        rpm) rpm -V --nomtime --nomode --nouser --nogroup "$1" || true ;;
        dpkg) dpkg --verify "$1" || true ;;
        pacman) pacman -Qkk "$1" 2>&1 | grep -v -e '(Modification time mismatch)$' -e '(Permissions mismatch)$' || true ;;
    esac
}

reinstall_package() {
    case "$(package_manager)" in
        rpm) sudo dnf -y reinstall "$1" ;;
        dpkg) sudo apt-get -y install --reinstall "$1" ;;
        pacman) sudo pacman -S --noconfirm "$1" ;;
    esac
}

firefox_installed_paths() {
    printf '%s\n' \
        /usr/share/mozilla/extensions/*/"$FIREFOX_EXTENSION" \
        /usr/lib*/mozilla/native-messaging-hosts/"$FIREFOX_NATIVE_HOST"
}

files_without_package() {
    local path file
    while read -r path; do
        while read -r file; do
            owning_package "$file" >/dev/null || echo "$file"
        done < <(find "$path")
    done
}

packages_with_modified_files() {
    local path package
    while read -r path; do
        while read -r package; do
            if modified_files_of "$package" | grep -qF "$path"; then
                echo "$package"
            fi
        done < <(owning_package "$path")
    done | sort -u
}

remove_unpackaged_files() {
    local stale
    mapfile -t stale < <(firefox_installed_paths | files_without_package)
    if ((${#stale[@]})); then
        sudo rm -rf "${stale[@]}"
        printf 'Usunięto plik spoza pakietu: %s\n' "${stale[@]}"
    fi
}

reinstall_modified_packages() {
    local package
    while read -r package; do
        echo "Pakiet $package ma pliki nadpisane lokalną kopią, przywracam je."
        if ! reinstall_package "$package"; then
            echo "Reinstalacja $package nie powiodła się; zainstaluj pakiet ponownie, np. przez tools/deploy.sh." >&2
            return 1
        fi
    done < <(firefox_installed_paths | packages_with_modified_files)
}

restore_firefox() {
    remove_unpackaged_files
    reinstall_modified_packages
    echo "Firefox: zostały tylko pliki z pakietu. Zamknij Firefoksa (także kiosk VOD), żeby je wczytał."
}

restore_gnome() {
    if [ -d "$GNOME_LOCAL_COPY" ]; then
        rm -rf "$GNOME_LOCAL_COPY"
        echo "GNOME: usunięto lokalną kopię $GNOME_LOCAL_COPY."
        echo "GNOME Shell wczyta kopię z pakietu po ponownym zalogowaniu."
    else
        echo "GNOME: brak lokalnej kopii w $GNOME_LOCAL_COPY."
    fi
    if [ ! -d "$GNOME_PACKAGED_COPY" ]; then
        echo "Uwaga: w $GNOME_PACKAGED_COPY nie ma kopii z pakietu Kasual Desktop." >&2
    fi
}

main() {
    local target
    (($#)) || set -- firefox gnome
    for target in "$@"; do
        case "$target" in
            firefox) restore_firefox ;;
            gnome) restore_gnome ;;
            *)
                echo "Użycie: $0 [firefox] [gnome]" >&2
                exit 2
                ;;
        esac
    done
}

main "$@"
