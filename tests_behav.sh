#!/bin/bash
# One entry point for the behavioral suite. `prepare` in one terminal, `run` in
# another (see tests/behavioral/README.md).
set -euo pipefail
cd "$(dirname "$0")"

usage() {
    cat >&2 <<'EOF'
Usage:
  tests_behav.sh prepare [--seed|--empty] [--dir P] [--display D] [--installed]
                         [--theme T]
                                                    seed a throwaway config and
                                                    launch KD with the test API on
                                                    (defaults to --seed; blocks);
                                                    --display puts KD on the named
                                                    screen, e.g. DP-1; --installed
                                                    tests the installed package
                                                    instead of the repo; --theme
                                                    dresses KD in simple,
                                                    liquid_glass or system
  tests_behav.sh run [ARGS...]                       run the scenarios; ARGS pass
                                                    straight to run.py (names,
                                                    --list, ...)
EOF
}

kasual_desktop_under_test() {
    local argument
    for argument in "$@"; do
        if [ "$argument" = --installed ]; then
            echo kasual-desktop
            return
        fi
    done
    echo ./kasual.sh
}

cmd="${1:-}"
shift || true

case "$cmd" in
    prepare)
        export_line="$(python3 tests/behavioral/prepare_config.py "$@")" || exit 1
        eval "$export_line"
        export KD_TEST_API=1
        exec "$(kasual_desktop_under_test "$@")"
        ;;
    run)
        exec python3 tests/behavioral/run.py --notify "$@"
        ;;
    *)
        usage
        exit 2
        ;;
esac
