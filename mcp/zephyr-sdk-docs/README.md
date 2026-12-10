# TI Zephyr SDK docs MCP server

Lets an AI agent search and read the TI Zephyr SDK documentation and the Zephyr project
documentation, and look up Kconfig options and C API declarations, without loading whole HTML
pages into context. It runs on your machine over stdio: the agent starts it on demand, so there
is no port, no daemon and no container.

## Set up

```bash
D=/path/to/ti-agentic-skills/mcp/zephyr-sdk-docs
claude mcp add ti-zephyr-sdk-docs -- uv run --no-project --with-requirements $D/requirements.txt $D/server.py
```

`uv` installs the pinned dependencies from `requirements.txt` on first run and caches them.
Without `uv`:

```bash
python3 -m venv ~/.cache/ti-zephyr-docs-mcp-venv
~/.cache/ti-zephyr-docs-mcp-venv/bin/pip install -r $D/requirements.txt
claude mcp add ti-zephyr-sdk-docs -- ~/.cache/ti-zephyr-docs-mcp-venv/bin/python $D/server.py
```

To search the docs installed with the SDK (offline), pass the SDK directory:
`claude mcp add ti-zephyr-sdk-docs -e TI_ZEPHYR_ROOT=$HOME/ti/mspm0_zephyr_sdk_01_00_00_02 -- ...`.
For Codex, Cursor and other agents, use the same command in their MCP config.

Needs Python 3.10+ and internet access to `texasinstruments.github.io` and
`docs.zephyrproject.org` (not for source `local`).

## Tools

| Tool | Purpose |
|---|---|
| `zephyr_docs_list_sources` | The sources: ti-zephyr families, the local SDK docs, Zephyr docs versions |
| `zephyr_docs_search(query, source, family, version, max_results)` | Ranked pages: `title`, `path`, `score` |
| `zephyr_docs_read(path, source, family, version, max_chars)` | One page as clean text (headings, code, tables) |
| `zephyr_kconfig(name, version)` | One Kconfig option: type, help, dependencies, selects, selected by, defaults, file:line |
| `zephyr_api(name, version)` | One C function, macro, struct or enum: declaration, header, documentation |

Sources:

| `source` | Content | Selector |
|---|---|---|
| `ti-zephyr` (default) | TI boards, SoC drivers, samples, applications, release notes, published at `texasinstruments.github.io/ti-zephyr/docs/ti-zephyr/<family>/` | `family`: `mspm0`, `mspm33`, `am13`, `am62l` |
| `local` | The same docs installed with the SDK (`<TI_ZEPHYR_ROOT>/docs/ti-zephyr/<family>`), matching the installed version | `family`; needs `TI_ZEPHYR_ROOT` |
| `zephyr` | docs.zephyrproject.org: kernel, APIs, devicetree, build system, twister | `version`: `latest` or a release like `4.4.0` |

Search, then read the `path` it returns with the same `source`, `family` and `version`. For a
known C name or Kconfig option, `zephyr_api` and `zephyr_kconfig` are exact; full-text search of
the upstream docs is broader and less precise. Use the Zephyr `version` of the SDK
(`zephyr/VERSION`, 4.4.0 for SDK 01.00.00.02) so the API matches the code.

`zephyr_kconfig` reads the upstream Kconfig database: options added by ti-zephyr or the TI Zephyr
fork are not in it, and the tool says so; read those in the SDK tree.

## Environment

| Variable | Default | Purpose |
|---|---|---|
| `TI_ZEPHYR_ROOT` | none | Installed SDK directory; enables source `local` |
| `TI_ZEPHYR_DOCS_DEFAULT_FAMILY` | `mspm0` | Family when none is given |
| `TI_ZEPHYR_DOCS_ZEPHYR_VERSION` | `latest` | Zephyr docs version when none is given |
| `TI_ZEPHYR_DOCS_MAX_PAGES` | `200` | Cached pages per source |
| `TI_ZEPHYR_DOCS_MCP_HOST` / `_PORT` | `127.0.0.1` / `7472` | Bind address for `--http` |

## Test

```bash
python3 tests/test_stdio.py                                 # current Python
python3 tests/test_stdio.py uv run --no-project --with-requirements requirements.txt
TI_ZEPHYR_ROOT=~/ti/mspm0_zephyr_sdk_01_00_00_02 python3 tests/test_stdio.py   # also source local
```

## Security

- Requests go only to `texasinstruments.github.io` and `docs.zephyrproject.org`; source `local`
  reads only under `<TI_ZEPHYR_ROOT>/docs/ti-zephyr`.
- `source`, `family`, `version`, `path`, Kconfig and C names are validated: absolute paths, `..`
  segments and unsafe characters are rejected, and queries over 500 characters are refused.
- Page caches are bounded; the oldest page is dropped first. No tokens are needed or read.
