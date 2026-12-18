# Installing skills

| Goal | Command |
|---|---|
| **Linux setup, no SDK needed** (skills + MCP, workspace `~/ti-linux-workspace`) | `./setup-linux-sdk.sh` |
| **Linux setup with an installed SDK** (adds profile + KB) | `./setup-linux-sdk.sh --workspace ~/ws --sdk /path/to/sdk` |
| List everything | `npx skills add TexasInstruments/ti-agentic-skills --list` |
| One skill (online) | `npx skills add TexasInstruments/ti-agentic-skills --skill <name> -a claude-code -y` |
| Selected skills (online) | repeat `--skill` |
| Global instead of project | add `-g` |
| Offline, whole category | `tools/install.sh --category <category>` |
| Offline, one skill | `tools/install.sh --skill <name>` |
| Claude Code plugin (whole category) | `/plugin install ti-linux-sdk-skills --marketplace TexasInstruments/ti-agentic-skills` |

## setup-linux-sdk.sh (recommended for Linux, no SDK needed)

The `setup-linux-sdk.sh` script at the repo root provides a one-command setup. `--sdk` is optional: without it the agent can find, download and install the SDK for you.

```bash
git clone https://github.com/TexasInstruments/ti-agentic-skills
cd ti-agentic-skills
./setup-linux-sdk.sh        # add --sdk /path/to/ti-processor-sdk-linux-<platform>-<version> if you have an SDK
cd ~/ti-linux-workspace && claude
```

It creates, inside the workspace:
- `.claude/skills/` with all Linux SDK skills
- `.claude/target-profile.yaml` (with `sdk.root` set when `--sdk` is given)
- `.claude/target-platform/` with the generated knowledge base (only with an SDK)
- `.mcp.json` registering the docs MCP

Claude Code asks you to approve the project MCP server the first time you start it in the workspace. The script targets Claude Code. For other agents use the online install below and register the MCP in that agent's own config.

### Options

| Flag | Purpose | Default |
|---|---|---|
| `--workspace <dir>` | Workspace to populate | `~/ti-linux-workspace` |
| `--sdk <path>` | SDK root with `Rules.make` | auto-detect from `TI_SDK_ROOT`, `PROCESSOR_SDK_LINUX`, or the parent or grandparent of this repo |
| `--mcp <url>` | Register a remote docs MCP at this URL instead of running it locally | local stdio |
| `--no-mcp` | Skip MCP registration | off |
| `--force` | Replace the skills, profile and `.mcp.json` if they already exist | off |

Without an SDK root the profile keeps a placeholder `sdk.root` and the knowledge base is skipped. Ask the agent to download and install an SDK with `ti-linux-sdk-setup`; it ends by giving you the same command with `--sdk <installed SDK> --force` added, ready to run. Existing skills, `target-profile.yaml` and `.mcp.json` are kept unless you pass `--force`. The workspace directory is created if needed.

### Docs MCP

The setup script registers the docs MCP in `<workspace>/.mcp.json` as a local stdio server. The agent starts it on demand, so there is no port and no container. It needs Python 3.10 or newer and internet access to `software-dl.ti.com`.

It runs with `uv run` when `uv` is installed, and otherwise from a virtualenv the script creates once in `~/.cache/ti-agentic-skills/docs-mcp-venv`.

`.mcp.json` holds the absolute path to `mcp/processor-sdk-docs/server.py` in this checkout, so keep the clone where it is. If you move it, rerun the script with `--force`.

## tools/install.sh (generic, for partial installs)

```bash
./tools/install.sh --category ti-linux-sdk-skills --dest ~/.claude/skills
./tools/install.sh --skill ti-linux-diagnostic --skill ti-linux-sdk-setup --dest ~/.claude/skills
./tools/install.sh --list
```

This only copies skills, into `./.claude/skills` unless you pass `--dest`. It does not set up the MCP, profile or knowledge base. Use `setup-linux-sdk.sh` for the full setup.

## Docs MCP without the setup script

```bash
D=/path/to/ti-agentic-skills/mcp/processor-sdk-docs
claude mcp add ti-processor-sdk-docs -- uv run --no-project --with-requirements $D/requirements.txt $D/server.py
```

No `uv`? Install the dependencies into a virtualenv and point the agent at its Python:

```bash
python3 -m venv ~/.cache/ti-docs-mcp-venv
~/.cache/ti-docs-mcp-venv/bin/pip install -r $D/requirements.txt
claude mcp add ti-processor-sdk-docs -- ~/.cache/ti-docs-mcp-venv/bin/python $D/server.py
```

See [mcp/processor-sdk-docs/README.md](../mcp/processor-sdk-docs/README.md) for the tools and settings.

## Other agents

For Codex, Cursor, Amp, etc., replace `-a claude-code` with `-a <agent>`.

```bash
npx skills add TexasInstruments/ti-agentic-skills --skill ti-linux-diagnostic -a codex
```
