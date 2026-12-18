#!/usr/bin/env bash
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
# One-command setup for TI Processor SDK Linux agent skills.
# Creates a workspace with skills, MCP registration, target profile, and knowledge base.

set -euo pipefail

usage() {
  cat <<'USAGE'
Usage: ./setup-linux-sdk.sh [--workspace <dir>] [options]

  --workspace <dir>      Workspace to populate (default: ~/ti-linux-workspace)
  --sdk <path>           SDK root (contains Rules.make); auto-detects from
                         TI_SDK_ROOT, PROCESSOR_SDK_LINUX, or repo parent
  --mcp <url>            Register a remote docs MCP at <url> instead of running it locally
  --no-mcp               Skip MCP registration
  --no-kb                Skip knowledge base generation
  --force                Replace existing workspace files
  -h|--help              Show this help

What it does:
  1. Installs every ti-linux-sdk-skills skill into <workspace>/.claude/skills and a CLAUDE.md
  2. Writes <workspace>/.claude/target-profile.yaml with sdk.root
  3. Generates knowledge base into <workspace>/.claude/target-platform/
  4. Registers ti-processor-sdk-docs MCP in <workspace>/.mcp.json

Docs MCP: runs locally over stdio, started by the agent on demand (no port, no Docker).
  With uv installed it runs through `uv run`; without uv a virtualenv is created
  once in ~/.cache/ti-agentic-skills/docs-mcp-venv.

Examples:
  ./setup-linux-sdk.sh                       # no SDK needed
  ./setup-linux-sdk.sh --workspace ~/ws --sdk /path/to/sdk
  ./setup-linux-sdk.sh --workspace ~/ws --no-mcp
  ./setup-linux-sdk.sh --workspace ~/ws --force
USAGE
}

workspace="${HOME}/ti-linux-workspace" sdk="" mcp_url="" no_mcp=0 generate_kb=1 force=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --workspace) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; workspace=$2; shift 2 ;;
    --sdk) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; sdk=$2; shift 2 ;;
    --mcp) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; mcp_url=$2; shift 2 ;;
    --no-mcp) no_mcp=1; shift ;;
    --no-kb) generate_kb=0; shift ;;
    --force) force=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "setup-linux-sdk.sh: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

mkdir -p "$workspace"
workspace="$(cd "$workspace" && pwd)"

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skills_src="$repo/skills/ti-linux-sdk-skills"
shared="$repo/shared/ti-linux-sdk-skills"

# 1. Install skills
echo "setup-linux-sdk.sh: installing skills to $workspace/.claude/skills"
mkdir -p "$workspace/.claude/skills"
installed=0
for s in "$skills_src"/*/; do
  [[ -f "$s/SKILL.md" ]] || continue
  name=$(basename "$s")
  if [[ -e "$workspace/.claude/skills/$name" ]]; then
    if [[ $force -eq 1 ]]; then
      rm -rf "$workspace/.claude/skills/$name"
    else
      echo "setup-linux-sdk.sh: keeping existing skill $name (use --force to replace)"
      continue
    fi
  fi
  cp -r "$s" "$workspace/.claude/skills/$name"
  installed=$((installed + 1))
done
echo "setup-linux-sdk.sh: installed $installed skills"

# Workspace instructions for the agent
if [[ -e "$workspace/CLAUDE.md" && $force -ne 1 ]]; then
  echo "setup-linux-sdk.sh: keeping existing CLAUDE.md (use --force to replace)"
else
  cp "$shared/workspace-CLAUDE.md" "$workspace/CLAUDE.md"
  {
    printf '\n## Re-running setup\n\n'
    printf 'This workspace was created by the command below. After an SDK is installed, give the user this\n'
    printf 'command with `--sdk <SDK root>` added (the directory that contains `Rules.make`), for them to run:\n\n'
    printf '```bash\n%q --workspace %q --force\n```\n' "$repo/setup-linux-sdk.sh" "$workspace"
  } >> "$workspace/CLAUDE.md"
fi

# 2. Auto-detect SDK
if [[ -z "$sdk" ]]; then
  for c in "${TI_SDK_ROOT:-}" "${PROCESSOR_SDK_LINUX:-}" "$repo/.." "$repo/../.."; do
    [[ -n "$c" && -f "$c/Rules.make" ]] && { sdk="$(cd "$c" && pwd)"; break; }
  done
fi
if [[ -n "$sdk" && ! -f "$sdk/Rules.make" ]]; then
  echo "setup-linux-sdk.sh: $sdk has no Rules.make; not an SDK root" >&2
  sdk=""
fi
[[ -n "$sdk" ]] && sdk="$(cd "$sdk" && pwd)"

# 3. Write target-profile.yaml
profile="$workspace/.claude/target-profile.yaml"
template="$shared/target-profile.yaml"
if [[ $force -eq 1 || ! -f "$profile" ]]; then
  if [[ -n "$sdk" ]]; then
    while IFS= read -r line; do
      if [[ $line == "  root: "* ]]; then printf "  root: %s\n" "$sdk"; else printf "%s\n" "$line"; fi
    done < "$template" > "$profile"
    echo "setup-linux-sdk.sh: SDK root $sdk"
  else
    cp "$template" "$profile"
    echo "setup-linux-sdk.sh: no SDK found. That is fine: start claude in the workspace and ask it to download and install the SDK"
  fi
fi

# 4. Generate knowledge base
if [[ "$generate_kb" -eq 1 && -n "$sdk" ]]; then
  if command -v python3 >/dev/null 2>&1 && [[ -f "$shared/gen-sdk-facts.py" ]]; then
    if python3 "$shared/gen-sdk-facts.py" --sdk-root "$sdk" --out-dir "$workspace/.claude/target-platform"; then
      echo "setup-linux-sdk.sh: knowledge base in $workspace/.claude/target-platform"
    else
      echo "setup-linux-sdk.sh: WARNING: knowledge base generation failed; run python3 $shared/gen-sdk-facts.py --sdk-root $sdk later" >&2
    fi
  else
    echo "setup-linux-sdk.sh: WARNING: python3 or gen-sdk-facts.py missing; knowledge base not generated" >&2
  fi
fi

# 5. MCP registration
json_str() {  # print $1 as a JSON string
  local s=${1//\\/\\\\}
  s=${s//\"/\\\"}
  s=${s//$'\n'/\\n}
  s=${s//$'\t'/\\t}
  printf '"%s"' "$s"
}

write_mcp_json() {
  if [[ -e "$workspace/.mcp.json" && $force -ne 1 ]]; then
    echo "setup-linux-sdk.sh: $workspace/.mcp.json exists; left unchanged (use --force to replace)"
    return
  fi
  printf '%s\n' "$1" > "$workspace/.mcp.json"
  echo "setup-linux-sdk.sh: wrote $workspace/.mcp.json"
}

register_mcp() {
  local server="$repo/mcp/processor-sdk-docs/server.py"
  if [[ -n "$mcp_url" ]]; then
    write_mcp_json "$(printf '{\n  "mcpServers": {\n    "ti-processor-sdk-docs": {"type": "http", "url": %s}\n  }\n}' "$(json_str "$mcp_url")")"
    return
  fi
  local cmd args
  if command -v uv >/dev/null 2>&1; then
    cmd="uv"
    args="\"run\", \"--no-project\", \"--with-requirements\", $(json_str "$(dirname "$server")/requirements.txt"), $(json_str "$server")"
  else
    local venv="${XDG_CACHE_HOME:-$HOME/.cache}/ti-agentic-skills/docs-mcp-venv"
    if [[ ! -x "$venv/bin/python" ]]; then
      echo "setup-linux-sdk.sh: uv not found; creating virtualenv $venv"
      if ! { python3 -m venv "$venv" && "$venv/bin/pip" install -q -r "$repo/mcp/processor-sdk-docs/requirements.txt"; }; then
        rm -rf "$venv"
        echo "setup-linux-sdk.sh: WARNING: could not install the docs MCP dependencies; install uv (https://docs.astral.sh/uv/) and rerun" >&2
        return
      fi
    fi
    cmd="$venv/bin/python"
    args="$(json_str "$server")"
  fi
  write_mcp_json "$(printf '{\n  "mcpServers": {\n    "ti-processor-sdk-docs": {"command": %s, "args": [%s]}\n  }\n}' "$(json_str "$cmd")" "$args")"
}

if [[ $no_mcp -eq 1 ]]; then
  echo "setup-linux-sdk.sh: MCP registration skipped (--no-mcp)"
else
  register_mcp
fi

if [[ -n "$sdk" ]]; then
  echo "setup-linux-sdk.sh: ready. Next: cd $workspace && claude, then describe your task"
else
  echo "setup-linux-sdk.sh: ready. Next: cd $workspace && claude, approve the MCP server, then say what you want,"
  echo "  e.g. \"boot my AM62P EVM\" or \"download and install the Linux SDK for AM62P\""
fi
