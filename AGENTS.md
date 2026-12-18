# Instructions for agents

First decide what the user wants.

## They want to use TI software, not change this repository

Boot a board, find or download an SDK, or build an image. Do this, then stop:

1. Run `./setup-linux-sdk.sh` from the repo root. It needs no SDK and creates `~/ti-linux-workspace`
   with the skills and the docs MCP. For Zephyr boards run `./setup-zephyr-sdk.sh --help` instead.
2. Tell the user to open a new terminal and run `cd ~/ti-linux-workspace && claude`, approve the MCP
   server when asked, then ask again, for example "boot my AM62P EVM". Skills load only when a
   session starts, so they are not available in this session.

If a command needs `sudo` and a password, give the user the exact command to run themselves.

## They want to change this repository

- Skills live in `skills/<category>/<skill>/SKILL.md`. Read `docs/skill-spec.md` first.
- Never hand-edit generated files: `.claude-plugin/marketplace.json`, `docs/CATALOG.md`,
  and vendored copies listed under `shared:` in `registry/<category>.yml`.
- Edit shared sources under `shared/<category>/`, then run `python3 tools/sync_shared.py`.
- After any change run: `python3 tools/sync_shared.py && python3 tools/build.py && python3 tools/validate.py`.
- Every skill must be self-contained: no links or script paths that leave its folder, and no
  hard dependency on a sibling skill.
- Commits need a DCO sign-off: `git commit -s`.
- Docs MCP (`mcp/processor-sdk-docs/`): dependency pins live only in `requirements.txt`. After changes
  to it or to `setup-linux-sdk.sh`, run `python3 mcp/processor-sdk-docs/tests/test_stdio.py`.
- Shell scripts must pass `shellcheck -S warning`.
- Limits enforced by `tools/validate.py`: SKILL.md <= 500 lines, description <= 1024 characters,
  skill name starts with its category prefix (`ti-linux-`).
- Follow `docs/trust-and-safety.md`: destructive steps need a dry run or confirmation; no secrets.
- Stage files by name; do not `git add -A` (workspace `.claude/` folders may be untracked).
