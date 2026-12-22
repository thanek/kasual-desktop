#!/bin/bash
set -euo pipefail
die() { echo "install-package: $*" >&2; exit 1; }
[[ $EUID -eq 0 ]] || die "run it through sudo"
dist=${1:?usage: install-package.sh DIST_DIR}

only_package() {
    local found=("$dist"/$1)
    [[ ${#found[@]} -eq 1 && -f ${found[0]} ]] || die "$dist must hold exactly one $1 package, found: ${found[*]}"
    echo "${found[0]}"
}

remove_copies_outside_the_package() {
    local copy
    for copy in /home/*/.local/share/gnome-shell/extensions/kasual-helper@consoledesktop.org \
                /home/*/.local/share/cinnamon/extensions/kasual-helper@consoledesktop.org \
                /usr/share/mozilla/extensions/*/kasual-pad@consoledesktop.org \
                /usr/lib*/mozilla/native-messaging-hosts/org.consoledesktop.kasual_desktop.json; do
        [[ -e $copy ]] || continue
        rm -rf "$copy"
        echo "install-package: removed a copy from outside the package: $copy"
    done
}

uninstall() {
    "$@" || true
    remove_copies_outside_the_package
}

if command -v dnf >/dev/null; then
    package=$(only_package '*.rpm')
    uninstall dnf -y remove kasual-desktop
    dnf -y install "$package"
    rpm -q kasual-desktop
elif command -v pacman >/dev/null; then
    package=$(only_package '*.pkg.tar.zst')
    uninstall pacman -R --noconfirm kasual-desktop
    pacman -U --noconfirm "$package"
    pacman -Q kasual-desktop
elif command -v apt-get >/dev/null; then
    package=$(only_package '*.deb')
    uninstall env DEBIAN_FRONTEND=noninteractive apt-get -y remove kasual-desktop
    DEBIAN_FRONTEND=noninteractive apt-get -y install "$package"
    dpkg-query -W kasual-desktop
else
    die "unknown package manager"
fi
