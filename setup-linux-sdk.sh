#!/usr/bin/env bash
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
# One-command setup for TI Processor SDK Linux agent skills.
# Creates a workspace with skills, MCP registration, target profile, and knowledge base.

set -euo pipefail

usage() {
  cat <<'USAGE'
Usage: ./setup-linux-sdk.sh --workspace <dir> [options]

  --workspace <dir>      Workspace to populate (default: .)
  --sdk <path>           SDK root (contains Rules.make); auto-detects from
                         TI_SDK_ROOT, PROCESSOR_SDK_LINUX, or repo parent
  --mcp-mode <mode>      auto|docker|stdio|none (default: auto)
  --mcp <url>            MCP HTTP endpoint (default: http://localhost:7471/mcp)
  --generate-kb          Generate knowledge base from SDK (default: on)
  --force                Replace existing workspace files
  -h|--help              Show this help

What it does:
  1. Installs all 18 ti-linux-sdk-skills into <workspace>/.claude/skills
  2. Writes <workspace>/.claude/target-profile.yaml with sdk.root
  3. Generates knowledge base into <workspace>/.claude/target-platform/
  4. Registers ti-processor-sdk-docs MCP in <workspace>/.mcp.json

MCP modes:
  auto    Try HTTP, else build/run Docker, else stdio
  docker  Build Docker image, start container, register HTTP endpoint
  stdio   Register python3 server.py with TI_PROCESSOR_SDK_DOCS_ROOT
  none    Skip MCP registration

Examples:
  ./setup-linux-sdk.sh --workspace ~/ws --sdk /path/to/sdk --mcp-mode auto
  ./setup-linux-sdk.sh --workspace ~/ws --mcp-mode docker
  ./setup-linux-sdk.sh --workspace ~/ws --mcp-mode none --generate-kb
  ./setup-linux-sdk.sh --workspace ~/ws --force
USAGE
}

workspace="" sdk="" mcp_mode="auto" mcp_url="http://localhost:7471/mcp" generate_kb=1 force=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --workspace) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; workspace=$2; shift 2 ;;
    --sdk) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; sdk=$2; shift 2 ;;
    --mcp-mode) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; mcp_mode=$2; shift 2 ;;
    --mcp) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; mcp_url=$2; shift 2 ;;
    --generate-kb) generate_kb=1; shift ;;
    --force) force=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "setup-linux-sdk.sh: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -n "$workspace" ]] || { echo "setup-linux-sdk.sh: --workspace is required" >&2; usage >&2; exit 2; }
workspace="$(cd "$workspace" && pwd)"

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skills_src="$repo/skills/ti-linux-sdk-skills"
shared="$repo/shared/ti-linux-sdk-skills"

# 1. Install skills
echo "setup-linux-sdk.sh: installing skills to $workspace/.claude/skills"
mkdir -p "$workspace/.claude/skills"
for s in "$skills_src"/*/; do
  [[ -f "$s/SKILL.md" ]] || continue
  name=$(basename "$s")
  [[ $force -eq 1 ]] && rm -rf "$workspace/.claude/skills/$name"
  cp -r "$s" "$workspace/.claude/skills/$name"
done
echo "setup-linux-sdk.sh: installed 18 skills"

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
    echo "setup-linux-sdk.sh: no SDK found; edit $profile (sdk.root)"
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
register_mcp() {
  local url="$1" mode="$2"
  case "$mode" in
    none)
      echo "setup-linux-sdk.sh: MCP registration skipped (--mcp-mode none)"
      ;;
    stdio)
      local docs_root="${TI_PROCESSOR_SDK_DOCS_ROOT:-$repo/mcp/processor-sdk-docs}"
      if [[ -e "$workspace/.mcp.json" && $force -ne 1 ]]; then
        echo "setup-linux-sdk.sh: $workspace/.mcp.json exists; left unchanged"
      else
        printf '{\n  "mcpServers": {\n    "ti-processor-sdk-docs": {\n      "command": "python3",\n      "args": ["%s/server.py"],\n      "env": { "TI_PROCESSOR_SDK_DOCS_ROOT": "%s" }\n    }\n  }\n}\n' "$docs_root" "$docs_root" > "$workspace/.mcp.json"
        echo "setup-linux-sdk.sh: wrote $workspace/.mcp.json (stdio mode, docs root: $docs_root)"
        echo "setup-linux-sdk.sh: requires: pip3 install \"mcp>=2.0\" beautifulsoup4 httpx uvicorn snowballstemmer pydantic"
      fi
      ;;
    docker)
      if ! docker image inspect ti-processor-sdk-docs-mcp >/dev/null 2>&1; then
        echo "setup-linux-sdk.sh: Docker image not found; building..."
        if docker build -t ti-processor-sdk-docs-mcp "$repo/mcp/processor-sdk-docs/"; then
          echo "setup-linux-sdk.sh: built ti-processor-sdk-docs-mcp"
        else
          echo "setup-linux-sdk.sh: ERROR: Docker build failed; falling back to stdio mode" >&2
          register_mcp "$url" "stdio"
          return
        fi
      fi
      if ! docker ps --format '{{.Names}}' | grep -q '^ti-processor-sdk-docs-mcp$'; then
        echo "setup-linux-sdk.sh: starting container..."
        docker run -d --name ti-processor-sdk-docs-mcp -p 7471:7471 ti-processor-sdk-docs-mcp
      fi
      if [[ -e "$workspace/.mcp.json" && $force -ne 1 ]]; then
        echo "setup-linux-sdk.sh: $workspace/.mcp.json exists; left unchanged"
      else
        printf '{\n  "mcpServers": {\n    "ti-processor-sdk-docs": {"type": "http", "url": "%s"}\n  }\n}\n' "$url" > "$workspace/.mcp.json"
        echo "setup-linux-sdk.sh: wrote $workspace/.mcp.json (Docker HTTP mode)"
      fi
      ;;
    auto|*)
      if command -v curl >/dev/null 2>&1 && curl -sf -m 2 "$url" >/dev/null 2>&1; then
        if [[ -e "$workspace/.mcp.json" && $force -ne 1 ]]; then
          echo "setup-linux-sdk.sh: $workspace/.mcp.json exists; left unchanged"
        else
          printf '{\n  "mcpServers": {\n    "ti-processor-sdk-docs": {"type": "http", "url": "%s"}\n  }\n}\n' "$url" > "$workspace/.mcp.json"
          echo "setup-linux-sdk.sh: wrote $workspace/.mcp.json (HTTP reachable)"
        fi
      elif command -v docker >/dev/null 2>&1 && docker image inspect ti-processor-sdk-docs-mcp >/dev/null 2>&1; then
        echo "setup-linux-sdk.sh: HTTP not reachable, Docker image exists; starting container..."
        docker run -d --name ti-processor-sdk-docs-mcp -p 7471:7471 ti-processor-sdk-docs-mcp 2>/dev/null || true
        if [[ -e "$workspace/.mcp.json" && $force -ne 1 ]]; then
          echo "setup-linux-sdk.sh: $workspace/.mcp.json exists; left unchanged"
        else
          printf '{\n  "mcpServers": {\n    "ti-processor-sdk-docs": {"type": "http", "url": "%s"}\n  }\n}\n' "$url" > "$workspace/.mcp.json"
          echo "setup-linux-sdk.sh: wrote $workspace/.mcp.json (Docker HTTP mode)"
        fi
      elif command -v docker >/dev/null 2>&1; then
        echo "setup-linux-sdk.sh: HTTP not reachable, Docker image missing; building..."
        if docker build -t ti-processor-sdk-docs-mcp "$repo/mcp/processor-sdk-docs/"; then
          docker run -d --name ti-processor-sdk-docs-mcp -p 7471:7471 ti-processor-sdk-docs-mcp
          if [[ -e "$workspace/.mcp.json" && $force -ne 1 ]]; then
            echo "setup-linux-sdk.sh: $workspace/.mcp.json exists; left unchanged"
          else
            printf '{\n  "mcpServers": {\n    "ti-processor-sdk-docs": {"type": "http", "url": "%s"}\n  }\n}\n' "$url" > "$workspace/.mcp.json"
            echo "setup-linux-sdk.sh: wrote $workspace/.mcp.json (Docker HTTP mode, built image)"
          fi
        else
          echo "setup-linux-sdk.sh: WARNING: Docker build failed; falling back to stdio mode" >&2
          register_mcp "$url" "stdio"
        fi
      else
        echo "setup-linux-sdk.sh: HTTP not reachable, Docker not available; falling back to stdio mode"
        register_mcp "$url" "stdio"
      fi
      ;;
  esac
}

if [[ "$mcp_mode" != "none" ]]; then
  register_mcp "$mcp_url" "$mcp_mode"
else
  echo "setup-linux-sdk.sh: docs MCP not registered; run: claude mcp add --transport http ti-processor-sdk-docs http://localhost:7471/mcp"
fi

echo "setup-linux-sdk.sh: ready. Next: cd $workspace && claude, then ask to set up the TI SDK workspace"
