SOURCES_THE_GUEST_RUNS=(tests_behav.sh tests/behavioral tools/autotest/guest)

include_with_parents() {
    local path parent
    for path in "$@"; do
        parent=$path
        while [[ $parent == */* ]]; do
            parent=${parent%/*}
            echo "--include=/$parent/"
        done
        echo "--include=/$path"
        echo "--include=/$path/***"
    done
}

sync_sources() {
    local includes
    mapfile -t includes < <(include_with_parents "${SOURCES_THE_GUEST_RUNS[@]}")
    mkdir -p "$SOURCES_HOST"
    rsync -a --delete --delete-excluded \
        --filter='P /tests/behavioral/artifacts/' --exclude=/tests/behavioral/artifacts/ --exclude=__pycache__/ \
        "${includes[@]}" --exclude='*' \
        "$REPO/" "$SOURCES_HOST/"
    mkdir -p "$ARTIFACTS"
    chmod 1777 "$ARTIFACTS"
}

vm_domain() { echo "${1%%:*}"; }
vm_host() { echo "${1#*:}"; }

vm_select() {
    local wanted=$1 entry name
    for entry in "${VMS[@]}"; do
        for name in ${wanted//,/ }; do
            [[ $entry == *"$name"* ]] && { echo "$entry"; break; }
        done
    done
}

system_virsh() { virsh -c qemu:///system "$@" >/dev/null 2>&1; }

bridge_up() { ip link show "$VM_BRIDGE" >/dev/null 2>&1; }

bridge_in_vm_zone() {
    firewall-cmd --state >/dev/null 2>&1 || return 0
    [[ $(firewall-cmd --get-zone-of-interface="$VM_BRIDGE" 2>/dev/null) == "$VM_FIREWALL_ZONE" ]]
}

no_vm_running() { [[ -z $(virsh -c "$LIBVIRT" list --state-running --name 2>/dev/null | tr -d '[:space:]') ]]; }

restart_vm_network() {
    system_virsh net-destroy "$LIBVIRT_NETWORK"
    system_virsh net-start "$LIBVIRT_NETWORK"
}

host_network_ready() {
    bridge_up || system_virsh net-start "$LIBVIRT_NETWORK" || true
    if ! bridge_up; then
        echo "no $VM_BRIDGE bridge: libvirt network '$LIBVIRT_NETWORK' did not start" \
            "(sudo systemctl enable --now virtnetworkd.service)" >&2
        return 1
    fi
    bridge_in_vm_zone && return 0
    no_vm_running && restart_vm_network
    bridge_in_vm_zone && return 0
    echo "$VM_BRIDGE is outside firewall zone '$VM_FIREWALL_ZONE', VMs will get no DHCP" \
        "(sudo firewall-cmd --zone=$VM_FIREWALL_ZONE --change-interface=$VM_BRIDGE)" >&2
    return 1
}

vm_running() { virsh -c "$LIBVIRT" list --state-running --name 2>/dev/null | grep -qx "$1"; }

vm_start() {
    local domain=$1 host=$2
    vm_running "$domain" || virsh -c "$LIBVIRT" start "$domain" >/dev/null
    for _ in $(seq 100); do
        ssh -o BatchMode=yes -o ConnectTimeout=3 "$ADMIN@$host" true 2>/dev/null && return 0
        sleep 3
    done
    echo "VM $domain ($host) does not answer over ssh" >&2
    return 1
}

vm_stop() {
    local domain=$1 host=$2
    vm_running "$domain" || return 0
    ssh -o BatchMode=yes -o ConnectTimeout=5 "$ADMIN@$host" sudo -n systemctl poweroff >/dev/null 2>&1 \
        || virsh -c "$LIBVIRT" shutdown "$domain" >/dev/null
    for _ in $(seq 90); do vm_running "$domain" || return 0; sleep 2; done
    echo "VM $domain did not power off within 3 min, destroying it" >&2
    virsh -c "$LIBVIRT" destroy "$domain" >/dev/null
}
