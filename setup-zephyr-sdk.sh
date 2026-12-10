#!/usr/bin/env bash
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
# One-command setup for TI Zephyr SDK agent skills.
# Creates a workspace with skills, target profile, and board knowledge base.

set -euo pipefail

usage() {
  cat <<'USAGE'
Usage: ./setup-zephyr-sdk.sh --workspace <dir> [options]

  --workspace <dir>      Workspace to populate (required)
  --sdk <path>           SDK install dir (~/ti/<soc>_zephyr_sdk_<version>) or west workspace
                         root (holds zephyr/ and ti-zephyr/); auto-detects from TI_ZEPHYR_ROOT,
                         ZEPHYR_BASE, or the only ~/ti/*_zephyr_sdk_* directory
  --board <target>       Board target, e.g. lp_mspm0g3507, lp_mspm33c321a, lp_am13e230,
                         am62l_evm/am62l3/a53; written to the profile and used for the
                         knowledge base
  --no-kb                Skip knowledge base generation
  --force                Replace installed skills and the profile (a rerun keeps them)
  -h|--help              Show this help

What it does:
  1. Installs every ti-zephyr-sdk-skills skill into <workspace>/.claude/skills
  2. Writes <workspace>/.claude/target-profile.yaml with sdk.root and board.target
  3. Generates the board knowledge base into <workspace>/.claude/ti-zephyr-facts/
     (one build of the TI hello sample; needs --board and the SDK venv from setup_env.sh)

No MCP server: the skills read the docs shipped in the SDK or the published ti-zephyr docs.

Examples:
  ./setup-zephyr-sdk.sh --workspace ~/ws --sdk ~/ti/mspm0_zephyr_sdk_01_00_00_02 --board lp_mspm0g3507
  ./setup-zephyr-sdk.sh --workspace ~/ws --no-kb
  ./setup-zephyr-sdk.sh --workspace ~/ws --board lp_am13e230 --force
USAGE
}

workspace="" sdk="" board="" generate_kb=1 force=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --workspace) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; workspace=$2; shift 2 ;;
    --sdk) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; sdk=$2; shift 2 ;;
    --board) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; board=$2; shift 2 ;;
    --no-kb) generate_kb=0; shift ;;
    --force) force=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "setup-zephyr-sdk.sh: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -n "$workspace" ]] || { echo "setup-zephyr-sdk.sh: --workspace is required" >&2; usage >&2; exit 2; }
mkdir -p "$workspace"
workspace="$(cd "$workspace" && pwd)"

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skills_src="$repo/skills/ti-zephyr-sdk-skills"
shared="$repo/shared/ti-zephyr-sdk-skills"

is_ws() { [[ -f "$1/zephyr/VERSION" && -d "$1/ti-zephyr" ]]; }

# 1. Install skills
echo "setup-zephyr-sdk.sh: installing skills to $workspace/.claude/skills"
mkdir -p "$workspace/.claude/skills"
installed=0 kept=0
for s in "$skills_src"/*/; do
  [[ -f "$s/SKILL.md" ]] || continue
  name=$(basename "$s")
  dst="$workspace/.claude/skills/$name"
  if [[ -e "$dst" && $force -ne 1 ]]; then
    kept=$((kept + 1))  # may hold the user's edits
    continue
  fi
  rm -rf "$dst"
  mkdir -p "$dst"
  cp -r "${s}." "$dst/"  # contents: a rerun must not nest the skill dir
  installed=$((installed + 1))
done
echo "setup-zephyr-sdk.sh: installed $installed skills"
[[ $kept -eq 0 ]] || echo "setup-zephyr-sdk.sh: $kept skills already installed; left unchanged (use --force to replace)"

# 2. Auto-detect SDK
if [[ -z "$sdk" ]]; then
  for c in "${TI_ZEPHYR_ROOT:-}" "${ZEPHYR_BASE:+$(dirname "$ZEPHYR_BASE")}"; do
    [[ -n "$c" ]] && is_ws "$c" && { sdk=$c; break; }
  done
fi
if [[ -z "$sdk" ]]; then
  found=()
  for c in "$HOME"/ti/*_zephyr_sdk_*/; do is_ws "$c" && found+=("${c%/}"); done
  if [[ ${#found[@]} -eq 1 ]]; then
    sdk=${found[0]}
  elif [[ ${#found[@]} -gt 1 ]]; then
    echo "setup-zephyr-sdk.sh: several SDKs in ~/ti; pick one with --sdk:" >&2
    printf '  %s\n' "${found[@]}" >&2
  fi
fi
if [[ -n "$sdk" ]] && ! is_ws "$sdk"; then
  echo "setup-zephyr-sdk.sh: $sdk has no zephyr/ and ti-zephyr/; not an SDK or west workspace" >&2
  sdk=""
fi
[[ -n "$sdk" ]] && sdk="$(cd "$sdk" && pwd)"

# 3. Write target-profile.yaml
profile="$workspace/.claude/target-profile.yaml"
template="$shared/target-profile.yaml"
if [[ $force -eq 1 || ! -f "$profile" ]]; then
  while IFS= read -r line; do
    if [[ -n "$sdk" && $line == "  root: "* ]]; then
      printf "  root: %s\n" "$sdk"
    elif [[ -n "$board" && $line == "  target: "* ]]; then
      printf "  target: %s\n" "$board"
    else
      printf "%s\n" "$line"
    fi
  done < "$template" > "$profile"
  if [[ -n "$sdk" ]]; then
    echo "setup-zephyr-sdk.sh: SDK root $sdk"
  else
    echo "setup-zephyr-sdk.sh: no SDK found; edit $profile (sdk.root)"
  fi
  [[ -n "$board" ]] || echo "setup-zephyr-sdk.sh: no --board; edit $profile (board.target)"
else
  echo "setup-zephyr-sdk.sh: $profile exists; left unchanged (use --force to replace)"
fi

# 4. Generate board knowledge base
gen="$workspace/.claude/skills/ti-zephyr-board-facts/scripts/gen-board-facts.py"
facts="$workspace/.claude/ti-zephyr-facts"
if [[ $generate_kb -eq 0 ]]; then
  echo "setup-zephyr-sdk.sh: knowledge base skipped (--no-kb)"
elif [[ -z "$sdk" || -z "$board" ]]; then
  echo "setup-zephyr-sdk.sh: knowledge base needs --sdk and --board; skipped"
elif [[ ! -f "$sdk/.venv/bin/activate" ]] && ! command -v west >/dev/null 2>&1; then
  echo "setup-zephyr-sdk.sh: WARNING: no $sdk/.venv and no west; run $sdk/setup_env.sh, then rerun" >&2
elif [[ ! -f "$gen" ]]; then
  echo "setup-zephyr-sdk.sh: WARNING: $gen missing; knowledge base not generated" >&2
else
  # subshell: the venv and TI_ZEPHYR_ROOT stay out of the caller's environment
  if (
    # shellcheck disable=SC1091
    [[ -f "$sdk/.venv/bin/activate" ]] && . "$sdk/.venv/bin/activate"
    export TI_ZEPHYR_ROOT="$sdk"
    cd "$workspace" && python3 "$gen" -b "$board" --out-dir "$facts" >/dev/null
  ); then
    echo "setup-zephyr-sdk.sh: knowledge base in $facts (${board//\//_}.md, .json)"
  else
    echo "setup-zephyr-sdk.sh: WARNING: knowledge base generation failed; ask the agent to run ti-zephyr-board-facts later" >&2
  fi
fi

echo "setup-zephyr-sdk.sh: ready. Next: cd $workspace && claude, then ask to get started with the TI Zephyr SDK"
