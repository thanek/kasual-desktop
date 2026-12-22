#!/bin/bash
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")

usage() {
    cat <<'EOF'
Passwordless sudo for ADMIN on each VM, once per VM (asks for the sudo password inside it).
  ./unlock-sudo.sh                 all VMs from autotest.conf
  ./unlock-sudo.sh fedora ubuntu   only these (part of the domain or host name)
EOF
}

[[ ${1:-} == -h || ${1:-} == --help ]] && { usage; exit 0; }
source "$here/config.sh"
source "$here/vm.sh"

[[ -t 0 ]] || { echo "run it in a terminal: sudo inside the VM asks for a password" >&2; exit 1; }
host_network_ready || exit 1
sync_sources
selected=("${VMS[@]}")
[[ $# -gt 0 ]] && mapfile -t selected < <(vm_select "$*")

for entry in "${selected[@]}"; do
    domain=$(vm_domain "$entry"); host=$(vm_host "$entry")
    was_running=0; vm_running "$domain" && was_running=1
    echo "==> $domain"
    vm_start "$domain" "$host"
    if ssh -o BatchMode=yes "$ADMIN@$host" sudo -n true 2>/dev/null; then
        echo "    already unlocked"
    else
        ssh -t "$ADMIN@$host" sudo "$GUEST/allow-passwordless-sudo.sh" "$ADMIN"
        ssh -o BatchMode=yes "$ADMIN@$host" sudo -n true
    fi
    (( was_running )) || vm_stop "$domain" "$host"
done
