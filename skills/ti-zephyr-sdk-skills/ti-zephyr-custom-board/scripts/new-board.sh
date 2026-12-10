#!/usr/bin/env bash
# SPDX-License-Identifier: BSD-3-Clause
# Start a custom board from a TI LaunchPad by copying its board files and renaming them.
#
#   new-board.sh -f <launchpad> -n <new-name> [-r <board-root>] [-v <vendor>] [--full-name "..."]
#
#   -f  LaunchPad to start from: lp_mspm0g3507, lp_mspm0g3519, lp_mspm0l2228, lp_mspm33c321a,
#       lp_am13e230 (its directory zephyr/boards/ti/<launchpad> must exist in the workspace)
#   -n  new board name: lowercase, digits and _ (e.g. acme_sensor), unique in the tree
#   -r  board root (default: ./boards-root); the board goes to <root>/boards/<vendor>/<name>
#   -v  vendor directory (default: custom)
#
# Copies board.yml, Kconfig.<board>, <board>_defconfig, <board>.dts, <board>.yaml, board.cmake and
# support/, renames the files, and replaces the board name, BOARD_<NAME> and the model strings.
# It does not touch the SDK. Build with:
#   west build -b <new-name> <app> -- -DBOARD_ROOT=<board-root>
# Refuses to overwrite an existing board directory. Prints the files to edit next.
set -euo pipefail

usage() { sed -n '3,17p' "$0" | sed 's/^# \{0,1\}//'; }

from="" name="" root="./boards-root" vendor="custom" full=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        -f) from=$2; shift 2 ;;
        -n) name=$2; shift 2 ;;
        -r) root=$2; shift 2 ;;
        -v) vendor=$2; shift 2 ;;
        --full-name) full=$2; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "new-board: unknown argument $1" >&2; usage >&2; exit 2 ;;
    esac
done
[[ -n "$from" && -n "$name" ]] || { usage >&2; exit 2; }
[[ "$name" =~ ^[a-z][a-z0-9_]*$ ]] || { echo "new-board: name must be lowercase letters, digits and _" >&2; exit 2; }
[[ "$vendor" =~ ^[a-z][a-z0-9_]*$ ]] || { echo "new-board: vendor must be lowercase letters, digits and _" >&2; exit 2; }
[[ "$name" != "$from" ]] || { echo "new-board: the new name must differ from $from" >&2; exit 2; }
# goes into YAML, a devicetree string and sed replacements: plain text only
if [[ -n "$full" && ! "$full" =~ ^[A-Za-z0-9][A-Za-z0-9\ ._()+/-]*$ ]]; then
    echo "new-board: --full-name may use letters, digits, spaces and . _ ( ) + / -" >&2; exit 2
fi

skill=$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")
# shellcheck source=/dev/null
. "$skill/scripts/ti-zephyr-env.sh" || exit 2
src="$TI_ZEPHYR_ROOT/zephyr/boards/ti/$from"
[[ -f "$src/board.yml" ]] || { echo "new-board: no board $from in $TI_ZEPHYR_ROOT/zephyr/boards/ti" >&2; exit 2; }
if grep -rqs --include=board.yml -E "^\s*name:\s*$name\s*$" "$TI_ZEPHYR_ROOT/zephyr/boards"; then
    echo "new-board: a board named $name already exists in the tree; pick another name" >&2; exit 2
fi
dst="$root/boards/$vendor/$name"
[[ -e "$dst" ]] && { echo "new-board: $dst exists; not overwriting" >&2; exit 2; }

up_from=$(printf '%s' "$from" | tr '[:lower:]' '[:upper:]')
up_name=$(printf '%s' "$name" | tr '[:lower:]' '[:upper:]')
full=${full:-$name}
full_sed=${full//\//\\/}  # "/" is the sed delimiter below; the other allowed characters are literal

mkdir -p "$dst"
# a failure part way must not leave a half-made board that blocks the next try
trap 'rm -rf "$dst"' ERR
for f in board.yml board.cmake "Kconfig.$from" "${from}_defconfig" "$from.dts" "$from.yaml" Kconfig.defconfig Kconfig; do
    [[ -f "$src/$f" ]] || continue
    cp "$src/$f" "$dst/${f//$from/$name}"
done
[[ -d "$src/support" ]] && cp -r "$src/support" "$dst/support"

# names: board, Kconfig symbol, identifier; model/full_name/name strings become the new full name
for f in "$dst"/*; do
    [[ -f "$f" ]] || continue
    sed -i -e "s/\b$from\b/$name/g" -e "s/\bBOARD_$up_from\b/BOARD_$up_name/g" "$f"
done
sed -i -E "s/^(  full_name:).*/\1 $full_sed/" "$dst/board.yml"
# board.yml vendor must be a registered devicetree vendor prefix; it is optional, so drop it
# unless -v names one (the board is not TI's any more)
if grep -q -E "^$vendor\s" "$TI_ZEPHYR_ROOT/zephyr/dts/bindings/vendor-prefixes.txt" 2>/dev/null; then
    sed -i -E "s|^(  vendor:).*|\1 $vendor|" "$dst/board.yml"
else
    sed -i -E "/^  vendor:/d" "$dst/board.yml"
    sed -i -E "/^vendor:/d" "$dst/$name.yaml"
fi
sed -i -E "s/^(name:).*/\1 $full_sed/" "$dst/$name.yaml"
sed -i -E "s/^(\s*model = ).*;/\1\"$full_sed\";/" "$dst/$name.dts"

trap - ERR
echo "new-board: created $dst from $from ($TI_ZEPHYR_TYPE workspace $TI_ZEPHYR_ROOT)"
(cd "$dst" && find . -type f | sort | sed 's|^\./|  |')
cat <<EOF
new-board: edit for your hardware, then build:
  $name.dts            console UART, LEDs/buttons (gpios), pin groups (pinctrl-0), enabled
                       peripherals (status), crystal/clock; keep the SoC .dtsi include
  ${name}_defconfig    board-level Kconfig defaults
  $name.yaml           twister: ram/flash KB, supported features
  support/openocd.cfg  only if your board uses another debug probe
  west build -b $name <app> -- -DBOARD_ROOT=$(cd "$root" && pwd)
EOF
