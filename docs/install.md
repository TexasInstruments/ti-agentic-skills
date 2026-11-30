# Installing skills

| Goal | Command |
|---|---|
| **Full Linux SDK setup** (skills + MCP + profile + KB) | `./setup-linux-sdk.sh --workspace ~/ws --sdk /path/to/sdk` |
| List everything | `npx skills add TexasInstruments/ti-agentic-skills --list` |
| One skill (online) | `npx skills add TexasInstruments/ti-agentic-skills --skill <name> -a claude-code -y` |
| Selected skills (online) | repeat `--skill` |
| Global instead of project | add `-g` |
| Offline, whole category | `tools/install.sh --category <category>` |
| Offline, one skill | `tools/install.sh --skill <name>` |
| Claude Code plugin (whole category) | `/plugin install ti-linux-sdk-skills --marketplace TexasInstruments/ti-agentic-skills` |

## setup-linux-sdk.sh (recommended for Linux SDK users)

The `setup-linux-sdk.sh` script at the repo root provides a one-command setup:

```bash
git clone https://github.com/TexasInstruments/ti-agentic-skills
cd ti-agentic-skills
./setup-linux-sdk.sh --workspace ~/my-workspace --sdk /path/to/ti-processor-sdk-linux-<platform>-<version>
cd ~/my-workspace && claude
```

It creates:
- `~/.claude/skills/` with all 18 Linux SDK skills
- `~/.claude/target-profile.yaml` with `sdk.root` set
- `~/.claude/target-platform/` with generated knowledge base
- `~/.mcp.json` registering the docs MCP

### Options

| Flag | Purpose | Default |
|---|---|---|
| `--workspace <dir>` | Workspace to populate | `.` |
| `--sdk <path>` | SDK root with `Rules.make` | auto-detect from `TI_SDK_ROOT`, `PROCESSOR_SDK_LINUX`, or repo parent |
| `--mcp <url>` | Register a remote docs MCP at this URL instead of running it locally | local stdio |
| `--no-mcp` | Skip MCP registration | off |
| `--no-kb` | Skip knowledge base generation | off |
| `--force` | Replace existing files | off |

### Docs MCP
The setup script registers the docs MCP in `<workspace>/.mcp.json` as a local stdio server. The agent starts it on demand, so there is no port and no container. It runs with `uv run` when `uv` is installed, and otherwise from a virtualenv the script creates once in `~/.cache/ti-agentic-skills/docs-mcp-venv`.

## tools/install.sh (generic, for partial installs)

```bash
./tools/install.sh --category ti-linux-sdk-skills --dest ~/.claude/skills
./tools/install.sh --skill ti-linux-diagnostic --skill ti-linux-sdk-setup --dest ~/.claude/skills
./tools/install.sh --list
```

This only copies skills. It does not set up MCP, profile or KB. Use `setup-linux-sdk.sh` for the full experience.

## Docs MCP without the setup script

```bash
D=/path/to/ti-agentic-skills/mcp/processor-sdk-docs
claude mcp add ti-processor-sdk-docs -- uv run --no-project --with-requirements $D/requirements.txt $D/server.py
```

No `uv`? Run `pip install -r mcp/processor-sdk-docs/requirements.txt` and use `python3` in place of `uv run`. See [mcp/processor-sdk-docs/README.md](../mcp/processor-sdk-docs/README.md).

## Other agents

For Codex, Cursor, Amp, etc., replace `-a claude-code` with `-a <agent>`.

```bash
npx skills add TexasInstruments/ti-agentic-skills --skill ti-linux-diagnostic -a codex
```
