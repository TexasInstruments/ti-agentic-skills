#!/usr/bin/env bash
# check-workspace.sh - read-only check of a TI Zephyr workspace; changes nothing.
#
#   scripts/check-workspace.sh [<workspace-root>]
#
# Prints one line per check (OK / WARN / FAIL) and exits 1 if any check failed.
# The workspace is an SDK installed from ti.com or a west workspace cloned from GitHub.
set -u

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ $# -ge 1 ] && export TI_ZEPHYR_ROOT="$1"
# shellcheck source=ti-zephyr-env.sh
. "$here/ti-zephyr-env.sh" || exit 1

fail=0
ok()   { printf 'OK    %s\n' "$*"; }
warn() { printf 'WARN  %s\n' "$*"; }
bad()  { printf 'FAIL  %s\n' "$*"; fail=1; }

echo "workspace: $TI_ZEPHYR_ROOT ($TI_ZEPHYR_TYPE)"
echo "family:    ${TI_ZEPHYR_FAMILY:-unknown}   sdk: ${TI_ZEPHYR_VERSION:-unknown}   zephyr: ${TI_ZEPHYR_BASE_VER:-unknown}"

# host commands
for c in git cmake ninja python3 dtc; do
    if command -v "$c" >/dev/null 2>&1; then ok "host: $c"
    elif [ -n "$TI_ZEPHYR_VENV" ] && [ -x "$TI_ZEPHYR_VENV/bin/$c" ]; then ok "host: $c (venv)"
    elif [ "$c" = dtc ]; then warn "host: dtc not found (needed only for some boards)"
    else bad "host: $c not found"
    fi
done
py=python3
[ -n "$TI_ZEPHYR_VENV" ] && py="$TI_ZEPHYR_VENV/bin/python3"
if "$py" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' 2>/dev/null; then
    ok "python: $("$py" --version 2>&1) (>= 3.12)"
else
    bad "python: $("$py" --version 2>&1) is older than 3.12"
fi

# venv and west
if [ -n "$TI_ZEPHYR_VENV" ]; then
    ok "venv: $TI_ZEPHYR_VENV"
    if "$TI_ZEPHYR_VENV/bin/python3" -c 'import elftools, yaml' 2>/dev/null; then
        ok "venv: Zephyr Python requirements present (elftools, yaml)"
    else
        bad "venv: Zephyr Python requirements missing (installer: source setup_env.sh; clone: west packages pip --install)"
    fi
    if grep -q 'ZEPHYR_SDK_INSTALL_DIR' "$TI_ZEPHYR_VENV/bin/activate" 2>/dev/null; then
        ok "venv: activate sets ZEPHYR_BASE and ZEPHYR_SDK_INSTALL_DIR"
    elif [ "$TI_ZEPHYR_TYPE" = installer ]; then
        bad "venv: activate does not set ZEPHYR_SDK_INSTALL_DIR (run: source $TI_ZEPHYR_ROOT/setup_env.sh)"
    fi
else
    if [ "$TI_ZEPHYR_TYPE" = installer ]; then
        bad "venv: $TI_ZEPHYR_ROOT/.venv missing (run: source $TI_ZEPHYR_ROOT/setup_env.sh)"
    else
        warn "venv: none in the workspace root; make sure the venv with west is active"
    fi
fi
if [ -d "$TI_ZEPHYR_ROOT/.west" ]; then
    ok "west: workspace registered ($TI_ZEPHYR_ROOT/.west)"
else
    bad "west: no .west in $TI_ZEPHYR_ROOT (installer: source setup_env.sh; clone: west init)"
fi

# toolchain
tc=${TI_ZEPHYR_TOOLCHAIN:-}
if [ -z "$tc" ] && [ "$TI_ZEPHYR_TYPE" = clone ]; then
    tc=$(ls -d "$HOME"/zephyr-sdk-* 2>/dev/null | sort -V | tail -n1)
fi
if [ -n "$tc" ] && [ -f "$tc/sdk_version" ]; then
    ok "toolchain: $tc (Zephyr SDK $(cat "$tc/sdk_version"))"
else
    bad "toolchain: Zephyr SDK not found (installer: toolchain/ missing, reinstall; clone: west sdk install --version 1.0.1)"
fi

# OpenOCD (not used by AM62L)
if [ "${TI_ZEPHYR_FAMILY:-}" = am62l ]; then
    ok "openocd: not needed for AM62L (boots from SD card)"
elif [ -n "$TI_ZEPHYR_OPENOCD" ]; then
    ok "openocd: $TI_ZEPHYR_OPENOCD"
    if [ -d "$TI_ZEPHYR_OPENOCD_SCRIPTS/target/ti" ] || ls "$TI_ZEPHYR_OPENOCD_SCRIPTS"/target/ti* >/dev/null 2>&1; then
        ok "openocd: TI target scripts in $TI_ZEPHYR_OPENOCD_SCRIPTS"
    else
        warn "openocd: no TI target scripts under $TI_ZEPHYR_OPENOCD_SCRIPTS"
    fi
elif [ "$TI_ZEPHYR_TYPE" = clone ]; then
    bad "openocd: no TI OpenOCD found; build TexasInstruments/ti-openocd branch ti-zephyr (see the ti-zephyr-sdk-setup skill, step 5)"
else
    bad "openocd: not found under $TI_ZEPHYR_ROOT/toolchain (reinstall the SDK)"
fi

# docs
[ -n "$TI_ZEPHYR_DOCS" ] && ok "docs: $TI_ZEPHYR_DOCS"
[ -n "$TI_ZEPHYR_DOCS_URL" ] && ok "docs: $TI_ZEPHYR_DOCS_URL"

exit $fail
