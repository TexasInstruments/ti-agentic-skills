# Installing skills

| Goal | Command |
|---|---|
| **Full Linux SDK setup** (skills + MCP + profile + KB) | `./setup-linux-sdk.sh --workspace ~/ws --sdk /path/to/sdk --mcp-mode auto` |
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
./setup-linux-sdk.sh --workspace ~/my-workspace --sdk /path/to/ti-processor-sdk-linux-<platform>-<version> --mcp-mode auto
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
| `--mcp-mode auto\|docker\|stdio\|none` | How to register the docs MCP | `auto` |
| `--mcp <url>` | HTTP endpoint for Docker/auto mode | `http://localhost:7471/mcp` |
| `--generate-kb` | Generate knowledge base | on |
| `--force` | Replace existing files | off |

### MCP modes
- `auto`: try HTTP, else build/run Docker, else stdio
- `docker`: build image if needed, start container, HTTP endpoint
- `stdio`: register `python3 server.py` with `TI_PROCESSOR_SDK_DOCS_ROOT`
- `none`: skip MCP registration

## tools/install.sh (generic, for partial installs)

```bash
./tools/install.sh --category ti-linux-sdk-skills --dest ~/.claude/skills
./tools/install.sh --skill ti-linux-diagnostic --skill ti-linux-sdk-setup --dest ~/.claude/skills
./tools/install.sh --list
```

This only copies skills. It does not set up MCP, profile or KB. Use `setup-linux-sdk.sh` for the full experience.

## MCP server requirements

The `ti-processor-sdk-docs` MCP server needs:
```bash
pip3 install "mcp>=2.0" beautifulsoup4 httpx uvicorn snowballstemmer pydantic
```

Docker users need the image:
```bash
docker build -t ti-processor-sdk-docs-mcp mcp/processor-sdk-docs/
```

## Other agents

For Codex, Cursor, Amp, etc., replace `-a claude-code` with `-a <agent>`.

```bash
npx skills add TexasInstruments/ti-agentic-skills --skill ti-linux-diagnostic -a codex
```
