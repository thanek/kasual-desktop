REPO=$(readlink -f "$here/../..")
LOCAL_CONFIG=${KD_AUTOTEST_CONFIG:-$here/autotest.conf}

LIBVIRT=qemu:///session
LIBVIRT_NETWORK=default
VM_BRIDGE=virbr0
VM_FIREWALL_ZONE=libvirt

ACCOUNTS=(kde gnome sway hyprland cosmic cinnamon)
declare -A VM_ACCOUNTS=()
declare -A SESSIONS=(
    [kde]="plasma"
    [gnome]="gnome ubuntu"
    [sway]="sway"
    [hyprland]="hyprland hyprland-uwsm"
    [cosmic]="cosmic"
    [cinnamon]="cinnamon-wayland"
)

SESSION_READY_TIMEOUT_S=60
SESSION_SETTLE_S=3
KD_READY_TIMEOUT_S=120
RUN_TIMEOUT_MIN=90

if [[ ! -f $LOCAL_CONFIG ]]; then
    echo "missing $LOCAL_CONFIG: copy $here/autotest.conf.example there and describe your VMs" >&2
    exit 2
fi
source "$LOCAL_CONFIG"

for required in SHARE_HOST SHARE_GUEST ADMIN VMS; do
    [[ -n ${!required:-} ]] || { echo "$LOCAL_CONFIG: $required is not set" >&2; exit 2; }
done

SOURCES_HOST=$SHARE_HOST/kasual-desktop
SOURCES_GUEST=$SHARE_GUEST/kasual-desktop
DIST_HOST=$SHARE_HOST/dist
DIST_GUEST=$SHARE_GUEST/dist
GUEST=$SOURCES_GUEST/tools/autotest/guest
ARTIFACTS=$SOURCES_HOST/tests/behavioral/artifacts
BUILD_DIST=build/autotest-dist
