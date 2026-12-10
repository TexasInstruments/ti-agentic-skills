#!/usr/bin/env bash
# SPDX-License-Identifier: BSD-3-Clause
# Measure what Kconfig changes save, by building them. Writes only into a scratch directory.
#
#   fp-try.sh -b <board> -a <app> [-w <work-dir>] [CONFIG_X=v[,CONFIG_Y=v] ...]
#
#   -w  scratch directory; must be new or empty (default: a new mktemp directory)
#
# Builds the app once as is (baseline), then once per candidate with the candidate's options added
# on the command line, and prints FLASH and RAM used and the change against the baseline, taken
# from the linker's "Memory region" table. A candidate with several options joined by "," is built
# as one change (e.g. CONFIG_LTO=y,CONFIG_ISR_TABLES_LOCAL_DECLARATION=y). Without candidates, a
# default list is tried, skipping options already at the candidate value in the baseline.
# A candidate whose build fails (Kconfig rejects it, or the app needs the option) is reported as
# "build failed" with no numbers. The app's own prj.conf and boards/ files are never changed.
set -euo pipefail

usage() { sed -n '3,15p' "$0" | sed 's/^# \{0,1\}//'; }

board="" app="" work=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        -b) board=$2; shift 2 ;;
        -a) app=$2; shift 2 ;;
        -w) work=$2; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        --) shift; break ;;
        -*) echo "fp-try: unknown option $1" >&2; usage >&2; exit 2 ;;
        *) break ;;
    esac
done
[[ -n "$board" && -n "$app" ]] || { usage >&2; exit 2; }
[[ -d "$app" ]] || { echo "fp-try: no app directory $app" >&2; exit 2; }
command -v west >/dev/null || { echo "fp-try: west not found; activate the workspace venv" >&2; exit 2; }
# builds go into a directory this script creates, so "rm -rf" below only removes its own output
if [[ -n "$work" ]]; then
    if [[ -e "$work" ]] && [[ -n "$(ls -A "$work" 2>/dev/null)" ]]; then
        echo "fp-try: $work exists and is not empty; give a new or empty scratch directory" >&2
        exit 2
    fi
    mkdir -p "$work"
else
    work=$(mktemp -d -t fp-try.XXXXXX)
fi

cands=("$@")
if [[ ${#cands[@]} -eq 0 ]]; then
    cands=(CONFIG_ASSERT=n CONFIG_LOG=n CONFIG_BOOT_BANNER=n CONFIG_CBPRINTF_NANO=y
           CONFIG_PICOLIBC_IO_LONG_LONG=n CONFIG_THREAD_NAME=n CONFIG_TIMESLICING=n
           CONFIG_EARLY_CONSOLE=n CONFIG_SHELL=n
           "CONFIG_LTO=y,CONFIG_ISR_TABLES_LOCAL_DECLARATION=y")
    defaults=1
else
    defaults=0
fi

# build <dir> [CONFIG...] -> prints "FLASH RAM" in bytes, or returns 1
build() {
    local dir=$1; shift
    local args=() log
    for o in "$@"; do args+=("-D$o"); done
    log="$dir.log"
    if ! west build -p always -b "$board" "$app" -d "$dir" -- "${args[@]}" >"$log" 2>&1; then
        return 1
    fi
    awk '
        function bytes(n, u) { return u=="B" ? n : u=="KB" ? n*1024 : u=="MB" ? n*1048576 : n*1073741824 }
        $1=="FLASH:" { f=bytes($2,$3) } $1=="RAM:" { r=bytes($2,$3) }
        END { if (f=="" && r=="") exit 1; printf "%d %d\n", f, r }' "$log"
}

echo "fp-try: board $board, app $app, scratch $work"
if ! base=$(build "$work/base"); then
    echo "fp-try: the baseline build failed; see $work/base.log" >&2
    exit 1
fi
read -r bf br <<<"$base"
printf '%-58s %9s %9s %8s %8s\n' "candidate" "FLASH" "RAM" "dFLASH" "dRAM"
printf '%-58s %9d %9d %8s %8s\n' "(baseline)" "$bf" "$br" "" ""

i=0
for c in "${cands[@]}"; do
    i=$((i + 1))
    IFS=, read -r -a opts <<<"$c"
    if [[ $defaults -eq 1 ]]; then
        skip=1
        for o in "${opts[@]}"; do
            k=${o%%=*} v=${o#*=}
            cur=$(sed -n "s/^$k=//p" "$work/base/zephyr/.config")
            [[ -z "$cur" ]] && cur=n
            [[ "$cur" == "$v" ]] || skip=0
        done
        # skip when no option of the candidate is visible in the baseline (feature not built in).
        # One visible option is enough: CONFIG_LTO is hidden until its partner option is set.
        known=0
        for o in "${opts[@]}"; do
            k=${o%%=*}
            grep -q -E "^($k=|# $k is not set)" "$work/base/zephyr/.config" && known=1
        done
        [[ $known -eq 0 ]] && skip=1
        [[ $skip -eq 1 ]] && continue
    fi
    if out=$(build "$work/c$i" "${opts[@]}"); then
        read -r f r <<<"$out"
        printf '%-58s %9d %9d %+8d %+8d\n' "$c" "$f" "$r" $((f - bf)) $((r - br))
    else
        printf '%-58s %9s %9s   build failed (%s)\n' "$c" "-" "-" "$work/c$i.log"
    fi
    rm -rf "$work/c$i"
done
echo "fp-try: negative = saved. Add the ones you keep to prj.conf, then rebuild and retest."
