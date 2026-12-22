#!/bin/bash
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")

usage() {
    cat <<'EOF'
Behavioral suite on VMs: packages -> each VM in turn -> each account -> prepare + run -> results.

  ./autotest.sh --full | OPTIONS [-- run.py ARGUMENTS]
  ./autotest.sh            this help

  --full                  everything: all VMs and accounts from autotest.conf
  --no-build              skip make, install the packages left in SHARE_HOST/dist
  --no-install            keep the package already installed on each VM
  --vm fedora,ubuntu      only these VMs (part of the domain or host name)
  --accounts kde,sway     only these accounts (a VM with none of them is skipped)
  --prepare-args "..."    tests_behav.sh prepare arguments, e.g. "--theme glass"
  --keep-running          leave the VMs running afterwards
  --verbose               everything on screen: steps, run.py output, log tails

The screen shows a tree of [time] vm/account / scenario: PASS|FAIL|SKIP|IGNORE.
Results: tools/autotest/results/<date>/<vm>/<account>/
  session.log (switch, KD start), prepare.log, run.log, artifacts/, status
plus summary.txt (the same tree), build.log, <vm>/install.log.
EOF
}

(( $# > 0 )) || { usage; exit 0; }

build=1 install=1 keep=0 verbose=0 failed=0 vm_filter="" account_filter="" prepare_args_text=""
run_args=()
while [[ $# -gt 0 ]]; do
    case $1 in
        --full) shift ;;
        --no-build) build=0; shift ;;
        --no-install) install=0; shift ;;
        --vm) vm_filter=$2; shift 2 ;;
        --accounts) account_filter=$2; shift 2 ;;
        --prepare-args) prepare_args_text=$2; shift 2 ;;
        --keep-running) keep=1; shift ;;
        --verbose) verbose=1; shift ;;
        -h|--help) usage; exit 0 ;;
        --) shift; run_args=("$@"); break ;;
        *) echo "unknown option $1 (--help)" >&2; exit 2 ;;
    esac
done
read -ra prepare_args <<< "$prepare_args_text"

source "$here/config.sh"
source "$here/vm.sh"

SCENARIO_COLUMN=22
SSH=(ssh -o BatchMode=yes -o ServerAliveInterval=30)

vms=("${VMS[@]}")
[[ -n $vm_filter ]] && mapfile -t vms < <(vm_select "$vm_filter")
[[ ${#vms[@]} -gt 0 ]] || { echo "no VM matches $vm_filter" >&2; exit 2; }

results=$here/results/$(date +%Y%m%d-%H%M%S)
mkdir -p "$results"
summary=$results/summary.txt
current_host="" current_account=""

say() { (( verbose )) || return 0; echo; echo "==> $*"; }

detail() { (( verbose )) || return 0; tail "$@"; }

stamp() { printf '[%(%H:%M:%S)T] %s\n' -1 "$1" | tee -a "$summary" | colorize; }

remote() {
    local user=$1 host=$2; shift 2
    "${SSH[@]}" "$user@$host" "$(printf '%q ' "$@")"
}

scenario_tree() {
    awk -v verbose="$verbose" -v column="$SCENARIO_COLUMN" '
        function show(name, mark, took) {
            if (name in shown) return
            shown[name] = 1
            count[mark]++
            printf "%s   %-*s %s%s\n", strftime("[%H:%M:%S]"), column, name ":", mark, took
            fflush()
        }
        BEGIN {
            verdict["OK"] = "PASS"; verdict["FAILED"] = "FAIL"
            verdict["SKIPPED"] = "SKIP"; verdict["IGNORED"] = "IGNORE"
            split("PASS FAIL SKIP IGNORE", order, " ")
            previous = "-"
        }
        verbose { print > "/dev/stderr" }
        candidate != "" { if ($0 == "") { current = candidate; started = systime() } candidate = "" }
        previous == "" && match($0, /^[a-z0-9_-]+: /) { candidate = substr($0, 1, RLENGTH - 2) }
        /^(OK|FAILED) — / && current != "" {
            show(current, verdict[$1], sprintf(" (%ds)", systime() - started)); current = ""
        }
        /^─/ { totals = 1 }
        totals && $2 != "—" && $1 in verdict { show($2, verdict[$1], "") }
        { previous = $0 }
        END {
            for (i = 1; i in order; i++)
                if (count[order[i]]) tally = tally (tally == "" ? "" : ", ") count[order[i]] " " order[i]
            if (tally != "") printf "%s   %s\n", strftime("[%H:%M:%S]"), tally
        }
    '
}

colorize() {
    if [[ -t 1 ]]; then
        local reset=$'\e[0m'
        sed -u -E "s/\<PASS\>/"$'\e[32m'"&$reset/g; s/\<FAIL\>/"$'\e[31m'"&$reset/g; s/\<(SKIP|IGNORE)\>/"$'\e[33m'"&$reset/g"
    else
        cat
    fi
}

record() {
    local dir=$results/$1/$2 status=$3
    echo "$status" > "$dir/status"
    [[ $status == OK ]] && return
    failed=1
    [[ $status == FAILED* ]] && grep -qE '^\[[0-9:]+\] +[a-z0-9_-]+: +FAIL' "$dir/tree" 2>/dev/null && return
    stamp "  $status"
}

vm_accounts() {
    local domain=$1 account
    for account in ${VM_ACCOUNTS[$domain]:-${ACCOUNTS[*]}}; do
        [[ -z $account_filter || ,$account_filter, == *,$account,* ]] && echo "$account"
    done
}

installed_version() {
    "${SSH[@]}" "$ADMIN@$1" 'kasual-desktop --version 2>/dev/null || echo "kasual-desktop not installed"'
}

vm_failed() {
    failed=1
    stamp "$1: $2"
}

on_interrupt() {
    trap - INT TERM
    echo; echo "interrupted, closing KD and Steam on $current_account@$current_host" >&2
    [[ -n $current_account ]] && remote "$current_account" "$current_host" "$GUEST/in-session.sh" stop || true
    [[ -n $current_host ]] && remote "$ADMIN" "$current_host" sudo "$GUEST/switch-session.sh" --restore || true
    exit 130
}
trap on_interrupt INT TERM

list_artifacts() {
    [[ -d $ARTIFACTS ]] || return 0
    ls -1 "$ARTIFACTS" | sort
}

collect_artifacts() {
    local before=$1 dir=$2 name
    mkdir -p "$dir/artifacts"
    comm -13 "$before" <(list_artifacts) | while IFS= read -r name; do
        cp -a "$ARTIFACTS/$name" "$dir/artifacts/"
    done
}

build_packages() {
    rm -rf "${REPO:?}/$BUILD_DIST" \
        && make -C "$REPO" DIST="$BUILD_DIST" \
        && mkdir -p "$DIST_HOST" \
        && rsync -a --delete "$REPO/$BUILD_DIST/" "$DIST_HOST/"
}

test_account() {
    local domain=$1 host=$2 account=$3
    local dir=$results/$domain/$account before rc prep
    mkdir -p "$dir"
    current_host=$host current_account=$account
    say "$domain / $account"
    stamp "$domain/$account:"

    if ! remote "$ADMIN" "$host" sudo "$GUEST/switch-session.sh" "$account" ${SESSIONS[$account]:-$account} \
            > "$dir/session.log" 2>&1 \
       || ! remote "$account" "$host" "$GUEST/in-session.sh" wait-session "$SESSION_SETTLE_S" "$SESSION_READY_TIMEOUT_S" >> "$dir/session.log" 2>&1; then
        detail -n 5 "$dir/session.log"
        record "$domain" "$account" "SESSION-FAILED"
        return
    fi

    before=$(mktemp)
    list_artifacts > "$before"

    remote "$account" "$host" "$GUEST/in-session.sh" prepare "${prepare_args[@]}" < /dev/null > "$dir/prepare.log" 2>&1 &
    prep=$!

    if remote "$account" "$host" "$GUEST/in-session.sh" wait-kd "$KD_READY_TIMEOUT_S" >> "$dir/session.log" 2>&1; then
        set +e
        timeout "${RUN_TIMEOUT_MIN}m" "${SSH[@]}" "$account@$host" \
            "$(printf '%q ' "$GUEST/in-session.sh" run "${run_args[@]}")" 2>&1 \
            | tee "$dir/run.log" | scenario_tree | tee -a "$summary" "$dir/tree" | colorize
        rc=${PIPESTATUS[0]}
        set -e
    else
        detail -n 5 "$dir/prepare.log" "$dir/session.log"
        rc=KD
    fi

    remote "$account" "$host" "$GUEST/in-session.sh" stop >> "$dir/session.log" 2>&1 || true
    for _ in $(seq 30); do kill -0 "$prep" 2>/dev/null || break; sleep 1; done
    kill "$prep" 2>/dev/null || true
    wait "$prep" 2>/dev/null || true

    collect_artifacts "$before" "$dir"
    rm -f "$before"
    current_account=""

    case $rc in
        0) record "$domain" "$account" "OK" ;;
        124) record "$domain" "$account" "TIMEOUT (${RUN_TIMEOUT_MIN} min)" ;;
        KD) record "$domain" "$account" "KD-NOT-STARTED" ;;
        *) record "$domain" "$account" "FAILED (rc=$rc)" ;;
    esac
}

prepare_and_test_vm() {
    local domain=$1 host=$2 account accounts
    mapfile -t accounts < <(vm_accounts "$domain")
    "${SSH[@]}" "$ADMIN@$host" sudo -n true \
        || { vm_failed "$domain" "no passwordless sudo (./unlock-sudo.sh)"; return; }

    if (( install )); then
        say "$domain: installing the package"
        if ! remote "$ADMIN" "$host" sudo "$GUEST/install-package.sh" "$DIST_GUEST" > "$results/$domain/install.log" 2>&1; then
            detail -n 20 "$results/$domain/install.log"
            vm_failed "$domain" "INSTALL-FAILED"
            return
        fi
        detail -n 1 "$results/$domain/install.log"
    fi
    stamp "$domain: $(installed_version "$host" || true)"

    for account in "${accounts[@]}"; do
        test_account "$domain" "$host" "$account"
    done

    remote "$ADMIN" "$host" sudo "$GUEST/switch-session.sh" --restore >/dev/null 2>&1 || true
}

test_vm() {
    local entry=$1 domain host was_running=0
    domain=$(vm_domain "$entry"); host=$(vm_host "$entry")
    [[ -n $(vm_accounts "$domain") ]] || return 0
    mkdir -p "$results/$domain"
    vm_running "$domain" && was_running=1
    say "$domain: start"
    if vm_start "$domain" "$host"; then
        prepare_and_test_vm "$domain" "$host"
    else
        vm_failed "$domain" "VM-NOT-UP"
    fi
    if (( keep )); then
        say "$domain: leaving the VM running, --keep-running was given"
    elif (( was_running )); then
        say "$domain: leaving the VM running, it was running before the tests"
    else
        say "$domain: powering off the VM, it was started for the tests"
        vm_stop "$domain" "$host"
    fi
}

host_network_ready || exit 1
sync_sources

if (( build )); then
    say "packages: make"
    if (( verbose )); then
        build_packages
    elif ! build_packages > "$results/build.log" 2>&1; then
        tail -n 20 "$results/build.log"
        exit 1
    fi
fi

stamp "start, results: $results"

for entry in "${vms[@]}"; do
    test_vm "$entry"
done

stamp "done"
(( ! failed ))
