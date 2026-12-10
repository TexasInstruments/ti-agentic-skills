#!/usr/bin/env bash
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
# Test setup-zephyr-sdk.sh without an SDK: a fresh workspace, a rerun that keeps local edits,
# and --force. Uses a stand-in SDK tree (zephyr/VERSION + ti-zephyr/) and --no-kb.
#
#   tools/test_setup_zephyr_sdk.sh
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
ok() { echo "ok  $*"; }

sdk="$tmp/sdk"
mkdir -p "$sdk/zephyr" "$sdk/ti-zephyr"
echo "VERSION_MAJOR = 4" > "$sdk/zephyr/VERSION"
want=$(find "$repo/skills/ti-zephyr-sdk-skills" -mindepth 2 -maxdepth 2 -name SKILL.md | wc -l)

# 1. a workspace that does not exist yet
ws="$tmp/new/ws"
"$repo/setup-zephyr-sdk.sh" --workspace "$ws" --sdk "$sdk" --board lp_mspm0g3507 --no-kb > "$tmp/out1"
have=$(find "$ws/.claude/skills" -mindepth 2 -maxdepth 2 -name SKILL.md | wc -l)
[[ $have -eq $want ]] || fail "fresh workspace: $have of $want skills installed"
ok "fresh workspace: $have skills installed"
grep -q "^  root: $sdk$" "$ws/.claude/target-profile.yaml" || fail "profile has no sdk.root $sdk"
grep -q "^  target: lp_mspm0g3507$" "$ws/.claude/target-profile.yaml" || fail "profile has no board.target"
ok "profile has sdk.root and board.target"

# 2. a rerun keeps the user's edits to skills and the profile, and does not nest skill dirs
skill="$ws/.claude/skills/ti-zephyr-build/SKILL.md"
echo "local edit" >> "$skill"
echo "# local edit" >> "$ws/.claude/target-profile.yaml"
"$repo/setup-zephyr-sdk.sh" --workspace "$ws" --sdk "$sdk" --no-kb > "$tmp/out2"
tail -1 "$skill" | grep -q "^local edit$" || fail "rerun overwrote an edited skill"
grep -q "^# local edit$" "$ws/.claude/target-profile.yaml" || fail "rerun overwrote the profile"
grep -q "already installed; left unchanged" "$tmp/out2" || fail "rerun did not report kept skills"
[[ ! -e "$ws/.claude/skills/ti-zephyr-build/ti-zephyr-build" ]] || fail "rerun nested a skill dir"
ok "rerun keeps edited skills and the profile"

# 3. --force replaces both
"$repo/setup-zephyr-sdk.sh" --workspace "$ws" --sdk "$sdk" --board lp_mspm0g3507 --no-kb --force > "$tmp/out3"
cmp -s "$skill" "$repo/skills/ti-zephyr-sdk-skills/ti-zephyr-build/SKILL.md" || fail "--force kept an edited skill"
! grep -q "^# local edit$" "$ws/.claude/target-profile.yaml" || fail "--force kept the edited profile"
ok "--force replaces skills and the profile"

echo "all passed"
