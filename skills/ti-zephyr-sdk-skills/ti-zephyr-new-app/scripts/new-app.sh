#!/usr/bin/env bash
# new-app.sh - create a freestanding Zephyr application for a TI board.
#
#   scripts/new-app.sh <app-dir> [-b <board-target>] [-n <name>]
#
# Creates <app-dir> with CMakeLists.txt, prj.conf, src/main.c, sample.yaml and an empty
# boards/<board>.overlay (when -b is given). Refuses to write into a non-empty directory.
# The app lives outside the SDK, so SDK updates never overwrite it; build it with the SDK venv
# active (`west build -b <board> <app-dir>`).
set -eu

# skill root = parent of scripts/; the template is in its assets/
skill=$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")
tpl="$skill/assets/app-template"
dir="" board="" name=""
while [ $# -gt 0 ]; do
    case "$1" in
        -b) board=$2; shift 2 ;;
        -n) name=$2; shift 2 ;;
        -h|--help) sed -n '2,9p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        -*) echo "new-app.sh: unknown option $1" >&2; exit 2 ;;
        *) [ -z "$dir" ] || { echo "new-app.sh: one app dir only" >&2; exit 2; }; dir=$1; shift ;;
    esac
done
[ -n "$dir" ] || { echo "usage: new-app.sh <app-dir> [-b <board-target>] [-n <name>]" >&2; exit 2; }
if [ -e "$dir" ] && [ -n "$(ls -A "$dir" 2>/dev/null)" ]; then
    echo "new-app.sh: $dir exists and is not empty; pick another directory" >&2
    exit 1
fi
[ -n "$name" ] || name=$(basename "$dir")
# CMake project names: letters, digits, underscores
proj=$(printf '%s' "$name" | tr -c 'A-Za-z0-9_' '_')

mkdir -p "$dir/src"
sed "s/@PROJECT@/$proj/" "$tpl/CMakeLists.txt" > "$dir/CMakeLists.txt"
cp "$tpl/prj.conf" "$dir/prj.conf"
cp "$tpl/main.c" "$dir/src/main.c"
sed "s/@NAME@/$proj/g" "$tpl/sample.yaml" > "$dir/sample.yaml"
if [ -n "$board" ]; then
    # a board target maps to a file name with / replaced by _
    mkdir -p "$dir/boards"
    printf '/* Devicetree changes for %s only. */\n' "$board" > "$dir/boards/${board//\//_}.overlay"
    printf '      - %s\n' "$board" >> "$dir/sample.yaml"
else
    # no platform_allow without a board: drop the empty key
    sed -i '/platform_allow:/d' "$dir/sample.yaml"
fi

echo "created $dir:"
(cd "$dir" && find . -type f | sort | sed 's|^\./|  |')
echo "build: west build -p always -b ${board:-<board-target>} $dir"
