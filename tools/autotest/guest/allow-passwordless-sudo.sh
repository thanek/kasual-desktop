#!/bin/bash
set -euo pipefail
user=${1:-${SUDO_USER:?usage: allow-passwordless-sudo.sh ACCOUNT}}
rule=/etc/sudoers.d/90-$user-nopasswd
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
printf '%s ALL=(ALL) NOPASSWD: ALL\n' "$user" > "$tmp"
visudo -cqf "$tmp"
install -o root -g root -m 0440 "$tmp" "$rule"
visudo -cq
echo "$(hostname): $rule"
