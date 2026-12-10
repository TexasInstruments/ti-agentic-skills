# shellcheck shell=bash
# ti-zephyr-env.sh - source this file; do not execute it.
#
#   source scripts/ti-zephyr-env.sh                  # auto-discover the workspace
#   TI_ZEPHYR_ROOT=/path/to/sdk source scripts/ti-zephyr-env.sh
#
# Finds a TI Zephyr workspace and exports what the other ti-zephyr-* skills need.
# Two kinds are recognized:
#   installer  SDK installed from ti.com (<soc>_zephyr_sdk_<ver>/ with setup_env.sh,
#              ti-zephyr/, zephyr/ and toolchain/). OpenOCD with TI support is in toolchain/.
#   clone      west workspace made with `west init -m .../ti-zephyr` (or .../zephyr),
#              toolchain from `west sdk install`, OpenOCD built by the user.
#
# Discovery order: $TI_ZEPHYR_ROOT; ZEPHYR_BASE from $TI_ZEPHYR_BUILD_DIR/CMakeCache.txt (set by
# scripts that take a build dir); $ZEPHYR_BASE (set by the activated venv); the current directory
# and its parents; sdk.root in ./.claude/target-profile.yaml or ./target-profile.yaml.
# The workspace root is the parent of ZEPHYR_BASE, so a build dir outside the workspace works.
#
# Exports (empty when unknown):
#   TI_ZEPHYR_ROOT       workspace root (directory holding zephyr/ and ti-zephyr/)
#   TI_ZEPHYR_TYPE       installer | clone
#   TI_ZEPHYR_FAMILY     mspm0 | mspm33 | am13 | am62l (installer: from the directory name;
#                        clone: from TI_BOARD if set)
#   TI_ZEPHYR_VERSION    installer: dotted SDK version from the directory name (01.00.00.02);
#                        clone: `git describe` of ti-zephyr
#   TI_ZEPHYR_BASE_VER   Zephyr version from zephyr/VERSION (4.4.0)
#   TI_ZEPHYR_VENV       Python venv to activate (.venv of the workspace, if present)
#   TI_ZEPHYR_TOOLCHAIN  Zephyr SDK toolchain directory (installer: toolchain/)
#   TI_ZEPHYR_OPENOCD    openocd binary that supports AM13/MSPM33 (installer: bundled one;
#                        clone: first of $TI_OPENOCD, /usr/local/bin/openocd, `command -v openocd`)
#   TI_ZEPHYR_OPENOCD_SCRIPTS  matching scripts directory
#   TI_ZEPHYR_DOCS       local HTML docs index for the family (installer only)
#   TI_ZEPHYR_DOCS_URL   published docs for the family
#   TI_ZEPHYR_FACTS_DIR  board knowledge base dir (./.claude/ti-zephyr-facts)
#   TI_ZEPHYR_KB         <board>.md in it, only if TI_BOARD is set and the file exists
#   TI_ZEPHYR_FACTS_JSON <board>.json in it, same condition (make them with ti-zephyr-board-facts)
# Returns 1 (and prints to stderr) if no workspace is found. Never calls exit.

_tz_warn() { printf 'ti-zephyr-env: %s\n' "$*" >&2; }

_tz_is_ws() { [ -d "$1/zephyr" ] && [ -f "$1/zephyr/VERSION" ] && [ -d "$1/ti-zephyr" ]; }

_tz_discover() {
    local d p r
    if [ -n "${TI_ZEPHYR_ROOT:-}" ]; then
        if _tz_is_ws "$TI_ZEPHYR_ROOT"; then (cd "$TI_ZEPHYR_ROOT" && pwd); return 0; fi
        _tz_warn "ignoring TI_ZEPHYR_ROOT='$TI_ZEPHYR_ROOT': no zephyr/ and ti-zephyr/ found"
    fi
    local zb=""
    if [ -n "${TI_ZEPHYR_BUILD_DIR:-}" ] && [ -f "$TI_ZEPHYR_BUILD_DIR/CMakeCache.txt" ]; then
        zb=$(sed -n 's/^ZEPHYR_BASE:PATH=//p' "$TI_ZEPHYR_BUILD_DIR/CMakeCache.txt" | head -n1)
    fi
    for d in "$zb" "${ZEPHYR_BASE:-}"; do
        [ -n "$d" ] || continue
        d=$(dirname "$d")
        if _tz_is_ws "$d"; then (cd "$d" && pwd); return 0; fi
    done
    d=$PWD
    while [ -n "$d" ] && [ "$d" != "/" ]; do
        if _tz_is_ws "$d"; then printf '%s\n' "$d"; return 0; fi
        d=$(dirname "$d")
    done
    for p in "$PWD/.claude/target-profile.yaml" "$PWD/target-profile.yaml"; do
        [ -f "$p" ] || continue
        r=$(awk '/^sdk:/{s=1;next} s&&/^[^ ]/{s=0} s&&$1=="root:"{sub(/^[^:]*:[ ]*/,"");sub(/[ ]*#.*/,"");gsub(/"/,"");print;exit}' "$p")
        r=${r/#\~/$HOME}
        if [ -n "$r" ] && _tz_is_ws "$r"; then (cd "$r" && pwd); return 0; fi
    done
    return 1
}

# board target -> family
_tz_family_of_board() {
    case "$1" in
        lp_mspm0*) echo mspm0 ;;
        lp_mspm33*) echo mspm33 ;;
        lp_am13*) echo am13 ;;
        am62l*) echo am62l ;;
        *) echo "" ;;
    esac
}

_tz_zephyr_version() {
    awk -F' *= *' '$1=="VERSION_MAJOR"{a=$2} $1=="VERSION_MINOR"{b=$2} $1=="PATCHLEVEL"{c=$2}
        END{if (a!="") printf "%s.%s.%s\n", a, b, c}' "$1/zephyr/VERSION"
}

_tz_main() {
    local root base fam ver
    root=$(_tz_discover) || {
        _tz_warn "no TI Zephyr workspace found (need zephyr/ and ti-zephyr/ side by side)."
        _tz_warn "set TI_ZEPHYR_ROOT=<sdk-install-dir or west workspace> and source this file again."
        return 1
    }
    base=$(basename "$root")
    export TI_ZEPHYR_ROOT="$root"
    export TI_ZEPHYR_BASE_VER
    TI_ZEPHYR_BASE_VER=$(_tz_zephyr_version "$root")

    if [ -f "$root/setup_env.sh" ] && [ -d "$root/toolchain" ]; then
        export TI_ZEPHYR_TYPE=installer
        # <soc>_zephyr_sdk_<aa>_<bb>_<cc>_<dd>; the AM13 installer is am13e2x, docs family am13
        fam=${base%%_zephyr_sdk_*}
        case "$fam" in am13*) fam=am13 ;; esac
        ver=${base##*_zephyr_sdk_}
        [ "$ver" = "$base" ] && ver="" || ver=${ver//_/.}
        export TI_ZEPHYR_FAMILY="$fam"
        export TI_ZEPHYR_VERSION="$ver"
        export TI_ZEPHYR_TOOLCHAIN="$root/toolchain"
        local oc
        oc=$(find "$root/toolchain/hosttools/sysroots" -path '*/usr/bin/openocd' -type f 2>/dev/null | head -n1)
        export TI_ZEPHYR_OPENOCD="$oc"
        export TI_ZEPHYR_OPENOCD_SCRIPTS=""
        [ -n "$oc" ] && TI_ZEPHYR_OPENOCD_SCRIPTS="$(dirname "$(dirname "$oc")")/share/openocd/scripts"
        export TI_ZEPHYR_DOCS=""
        [ -f "$root/docs/ti-zephyr/$fam/index.html" ] && TI_ZEPHYR_DOCS="$root/docs/ti-zephyr/$fam/index.html"
    else
        export TI_ZEPHYR_TYPE=clone
        export TI_ZEPHYR_FAMILY
        TI_ZEPHYR_FAMILY=$(_tz_family_of_board "${TI_BOARD:-}")
        export TI_ZEPHYR_VERSION
        TI_ZEPHYR_VERSION=$(git -C "$root/ti-zephyr" describe --tags --always 2>/dev/null || true)
        export TI_ZEPHYR_TOOLCHAIN="${ZEPHYR_SDK_INSTALL_DIR:-}"
        local c
        export TI_ZEPHYR_OPENOCD="" TI_ZEPHYR_OPENOCD_SCRIPTS=""
        for c in "${TI_OPENOCD:-}" /usr/local/bin/openocd "$(command -v openocd 2>/dev/null)"; do
            [ -n "$c" ] && [ -x "$c" ] || continue
            case "$c" in */zephyr-sdk*/hosttools/*) continue ;; esac  # stock one: no AM13/MSPM33
            TI_ZEPHYR_OPENOCD="$c"
            TI_ZEPHYR_OPENOCD_SCRIPTS="$(dirname "$(dirname "$c")")/share/openocd/scripts"
            break
        done
        export TI_ZEPHYR_DOCS=""
    fi

    export TI_ZEPHYR_VENV=""
    [ -f "$root/.venv/bin/activate" ] && TI_ZEPHYR_VENV="$root/.venv"
    export TI_ZEPHYR_DOCS_URL=""
    [ -n "$TI_ZEPHYR_FAMILY" ] && \
        TI_ZEPHYR_DOCS_URL="https://texasinstruments.github.io/ti-zephyr/docs/ti-zephyr/$TI_ZEPHYR_FAMILY/"
    export TI_ZEPHYR_FACTS_DIR="${TI_ZEPHYR_FACTS_DIR:-$PWD/.claude/ti-zephyr-facts}"
    export TI_ZEPHYR_KB="" TI_ZEPHYR_FACTS_JSON=""
    if [ -n "${TI_BOARD:-}" ]; then
        local stem=${TI_BOARD//\//_}
        [ -f "$TI_ZEPHYR_FACTS_DIR/$stem.md" ] && TI_ZEPHYR_KB="$TI_ZEPHYR_FACTS_DIR/$stem.md"
        [ -f "$TI_ZEPHYR_FACTS_DIR/$stem.json" ] && TI_ZEPHYR_FACTS_JSON="$TI_ZEPHYR_FACTS_DIR/$stem.json"
    fi
    return 0
}

_tz_main
