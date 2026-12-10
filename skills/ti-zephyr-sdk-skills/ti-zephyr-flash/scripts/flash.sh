#!/usr/bin/env bash
# flash.sh - flash a built Zephyr application to a TI board with west.
#
#   scripts/flash.sh [-d <build-dir>] [-s <probe-serial>] [--dry-run] [-- <extra west flash args>]
#
# Writes the board's flash (MSPM0, MSPM33, AM13 over OpenOCD) or loads RAM over USB DFU (AM62L).
# --dry-run prints the west command and the OpenOCD in use, and changes nothing.
# Picks the OpenOCD with TI support for the workspace:
#   installer  the one in <sdk>/toolchain (west finds it; no flags added)
#   clone      $TI_OPENOCD, /usr/local/bin/openocd or openocd on PATH, passed with
#              --openocd/--openocd-search, because west otherwise uses the stock OpenOCD of the
#              Zephyr SDK toolchain, which cannot flash AM13 or MSPM33.
set -eu

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
build=build
serial=""
dry=0
extra=()
while [ $# -gt 0 ]; do
    case "$1" in
        -d) build=$2; shift 2 ;;
        -s) serial=$2; shift 2 ;;
        --dry-run) dry=1; shift ;;
        --) shift; extra=("$@"); break ;;
        -h|--help) sed -n '2,13p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "flash.sh: unknown option $1" >&2; exit 2 ;;
    esac
done

[ -f "$build/CMakeCache.txt" ] || { echo "flash.sh: $build is not a build directory (run west build first)" >&2; exit 1; }
board=$(sed -n 's/^BOARD:STRING=//p' "$build/CMakeCache.txt" | head -n1)
runner=$(sed -n 's/^flash-runner: //p' "$build/zephyr/runners.yaml" 2>/dev/null | head -n1)
[ -n "$board" ] || { echo "flash.sh: cannot read BOARD from $build/CMakeCache.txt" >&2; exit 1; }
export TI_BOARD="$board" TI_ZEPHYR_BUILD_DIR="$build"
# shellcheck source=ti-zephyr-env.sh
. "$here/ti-zephyr-env.sh" || exit 1

cmd=(west flash -d "$build")
case "$runner" in
    openocd)
        used=$(awk '/^  openocd:/{print $2; exit}' "$build/zephyr/runners.yaml")
        if [ "$TI_ZEPHYR_TYPE" = clone ]; then
            if [ -z "$TI_ZEPHYR_OPENOCD" ]; then
                echo "flash.sh: no TI OpenOCD found. Build TexasInstruments/ti-openocd branch ti-zephyr" >&2
                echo "          (references/build-ti-openocd.md) or set TI_OPENOCD=/path/to/bin/openocd." >&2
                exit 1
            fi
            cmd+=(--openocd "$TI_ZEPHYR_OPENOCD" --openocd-search "$TI_ZEPHYR_OPENOCD_SCRIPTS")
            used=$TI_ZEPHYR_OPENOCD
        fi
        [ -n "$serial" ] && cmd+=(--cmd-pre-init "adapter serial $serial")
        echo "board:   $board (runner openocd)"
        echo "openocd: $used"
        ;;
    ti_k3_dfu)
        echo "board:   $board (runner ti_k3_dfu, USB DFU, loads RAM only)"
        echo "         Set the BOOTMODE switches to USB DFU and connect the USB DFU port first."
        command -v dfu-util >/dev/null 2>&1 || echo "flash.sh: warning: dfu-util not found (sudo apt install dfu-util)" >&2
        ;;
    *)
        echo "board:   $board (runner ${runner:-unknown})"
        ;;
esac
cmd+=("${extra[@]}")

printf 'command:'; printf ' %q' "${cmd[@]}"; printf '\n'
[ "$dry" -eq 1 ] && { echo "dry run: nothing flashed"; exit 0; }
exec "${cmd[@]}"
