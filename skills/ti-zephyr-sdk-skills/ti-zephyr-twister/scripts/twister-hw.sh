#!/usr/bin/env bash
# twister-hw.sh - run twister for one TI board, build-only or on hardware.
#
#   scripts/twister-hw.sh -p <board-target> -T <test-or-sample-dir> [-T ...] [-s <probe-serial>]
#                         [--build-only] [--dry-run] [-O <out-dir>] [-- <extra twister args>]
#
# Hardware mode (default) flashes the board and reads its console, so it needs -s <probe-serial>
# (the part after CMSIS-DAP_ in /dev/serial/by-id, e.g. MG350001). It adds:
#   --device-testing --device-serial <that probe's -if00 port> --device-serial-baud 115200
#   --west-flash=--cmd-pre-init=adapter serial <serial>      (pins OpenOCD to that probe; twister
#                                                             does not pass the serial for XDS110)
#   --openocd/--openocd-search for a west clone (the stock Zephyr SDK OpenOCD cannot flash AM13/MSPM33)
# --dry-run prints the twister command and changes nothing.
set -eu

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
board="" serial="" out="twister-out" build_only=0 dry=0
tests=() extra=()
while [ $# -gt 0 ]; do
    case "$1" in
        -p) board=$2; shift 2 ;;
        -T) tests+=(-T "$2"); shift 2 ;;
        -s) serial=$2; shift 2 ;;
        -O) out=$2; shift 2 ;;
        --build-only) build_only=1; shift ;;
        --dry-run) dry=1; shift ;;
        --) shift; extra=("$@"); break ;;
        -h|--help) sed -n '2,14p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "twister-hw.sh: unknown option $1" >&2; exit 2 ;;
    esac
done
[ -n "$board" ] && [ ${#tests[@]} -gt 0 ] || { echo "twister-hw.sh: need -p <board-target> and -T <dir>" >&2; exit 2; }

export TI_BOARD="$board"
# shellcheck source=ti-zephyr-env.sh
. "$here/ti-zephyr-env.sh" || exit 1

cmd=(west twister -p "$board" "${tests[@]}" -O "$out")
if [ "$build_only" -eq 1 ]; then
    cmd+=(--build-only)
else
    [ -n "$serial" ] || {
        echo "twister-hw.sh: hardware mode needs -s <probe-serial> (or use --build-only):" >&2
        ls /dev/serial/by-id/ 2>/dev/null | sed -n 's/.*CMSIS-DAP_\(.*\)-if00$/  \1/p' >&2
        exit 2
    }
    port=$(ls /dev/serial/by-id/*"CMSIS-DAP_${serial}-if00" 2>/dev/null | head -n1)
    [ -n "$port" ] || { echo "twister-hw.sh: no console port for probe $serial in /dev/serial/by-id" >&2; exit 1; }
    wf="--cmd-pre-init=adapter serial $serial"
    if [ "$TI_ZEPHYR_TYPE" = clone ] && [ "${TI_ZEPHYR_FAMILY:-}" != am62l ]; then
        [ -n "$TI_ZEPHYR_OPENOCD" ] || { echo "twister-hw.sh: no TI OpenOCD found (build TexasInstruments/ti-openocd branch ti-zephyr, or set TI_OPENOCD)" >&2; exit 1; }
        wf="--openocd=$TI_ZEPHYR_OPENOCD,--openocd-search=$TI_ZEPHYR_OPENOCD_SCRIPTS,$wf"
    fi
    cmd+=(--device-testing --device-serial "$port" --device-serial-baud 115200 "--west-flash=$wf")
fi
cmd+=("${extra[@]}")

printf 'command:'; printf ' %q' "${cmd[@]}"; printf '\n'
[ "$dry" -eq 1 ] && { echo "dry run: nothing built or flashed"; exit 0; }
exec "${cmd[@]}"
