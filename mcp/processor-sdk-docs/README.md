# TI Processor SDK docs MCP server

Lets an AI agent search and read TI Processor SDK documentation without loading
whole HTML pages into context. It runs on your machine over stdio: the agent
starts it on demand, so there is no port, no daemon and no container.

## Set up

```bash
D=/path/to/ti-agentic-skills/mcp/processor-sdk-docs
claude mcp add ti-processor-sdk-docs -- uv run --no-project --with-requirements $D/requirements.txt $D/server.py
```

`uv` installs the pinned dependencies from `requirements.txt` on first run and
caches them, so there is nothing to install. Without `uv`:

```bash
python3 -m venv ~/.cache/ti-docs-mcp-venv
~/.cache/ti-docs-mcp-venv/bin/pip install -r $D/requirements.txt
claude mcp add ti-processor-sdk-docs -- ~/.cache/ti-docs-mcp-venv/bin/python $D/server.py
```

`setup-linux-sdk.sh` does either of these for you and writes `.mcp.json`. For
Codex, Cursor and other agents, use the same command in their MCP config.

Needs Python 3.10+ and internet access to `software-dl.ti.com`.

## Tools

| Tool | Purpose |
|---|---|
| `ti_processor_sdk_docs_list_variants` | Supported `(device, os)` combinations |
| `ti_processor_sdk_docs_list_versions(device)` | SDK versions published on ti.com |
| `ti_processor_sdk_docs_list_downloads(device, version)` | Official TI Linux release download entries, URLs, descriptions, sizes and available SHA-256 values |
| `ti_processor_sdk_docs_search(query, device, os, version, rt, source, max_results)` | Ranked list of pages: `title`, `path`, `score` |
| `ti_processor_sdk_docs_read(path, device, os, version, rt, source)` | One page as clean text |
| `ti_processor_sdk_docs_list_assets(path, device, os, version, source, content_only)` | Images and diagrams on a page, with caption and surrounding text; Graphviz diagrams include their DOT source |
| `ti_processor_sdk_docs_get_asset(asset_path, device, os, version, source)` | One asset as base64 (max 2 MB) |

`device` defaults to `AM62X`, `os` to `linux`, `version` to `latest`. Pass them
explicitly. `version` accepts `latest`, a full version such as `12_01_00_05_03`,
or a short alias such as `12.01`. `source` is `software-dl` (versioned, default)
or `github` (latest master only). Search then read: use the `path` from search
results as the `path` for read, with the same `device`, `os`, `version`, `rt`
and `source`.

Download discovery uses the device's official Linux SDK page. Documentation
variants are not a guarantee of download availability. `list_downloads` defaults
version to the TI-designated latest release, reports development links separately,
and returns missing SHA-256 values as null. It reads metadata only and does not
fetch artifacts. Verify board compatibility before choosing a file.

Every call is scoped to one variant, so any mix of devices, OS types and
versions can be used in parallel in one session. Indexes are fetched on first
use and kept in memory, so repeat calls take about a millisecond.

## Environment variables

All optional.

| Variable | Default | Purpose |
|---|---|---|
| `TI_PROCESSOR_SDK_DEFAULT_DEVICE` | `AM62X` | Default `device` |
| `TI_PROCESSOR_SDK_DEFAULT_OS` | `linux` | Default `os` |
| `TI_PROCESSOR_SDK_DEFAULT_RT` | `false` | Default `rt` (`1`/`true`/`yes`) |
| `TI_PROCESSOR_SDK_CATALOG_TTL` | `86400` | Seconds between catalog refreshes |
| `TI_PROCESSOR_SDK_MAX_INDEXES` | `50` | Variants kept in memory |
| `TI_PROCESSOR_SDK_MAX_CONCURRENT_FETCHES` | `10` | Simultaneous HTTP fetches |
| `TI_PROCESSOR_SDK_MAX_PAGES_PER_VARIANT` | `200` | Cached pages per variant |
| `TI_PROCESSOR_SDK_MAX_ASSETS_PER_VARIANT` | `200` | Cached assets |
| `TI_PROCESSOR_SDK_MAX_ASSET_BYTES` | `2097152` | `get_asset` size limit |
| `GITHUB_TOKEN` | none | Raises the GitHub API limit for the catalog from 60 to 5000 requests/hour |

Behind a proxy, set `HTTPS_PROXY` in the server's environment.

## Running it as an HTTP server

For a shared host, or a hosted endpoint later:

```bash
python3 server.py --http          # 127.0.0.1:7471, path /mcp
claude mcp add --transport http ti-processor-sdk-docs http://127.0.0.1:7471/mcp
```

Set `TI_PROCESSOR_SDK_MCP_HOST` and `TI_PROCESSOR_SDK_MCP_PORT` to change the
bind address and port. The server has no authentication, so keep it on
loopback or put it behind an authenticating proxy.

## Security

- The server builds requests only for `software-dl.ti.com`, `www.ti.com` (version lists), `texasinstruments.github.io` and `api.github.com` (catalog).
- `device`, `os`, `version`, `source`, `path` and `query` are validated. Absolute paths, `..` segments and unsafe characters are rejected, and queries over 500 characters are refused.
- Memory is bounded: when a limit is reached, the oldest cached variant, page or asset is dropped first.

## Test

From this directory:

```bash
python3 tests/test_stdio.py                      # current Python, deps installed
python3 tests/test_stdio.py uv run --no-project --with-requirements requirements.txt   # via uv
```

Starts the server over stdio, lists the tools, runs a live search and read
against `software-dl.ti.com`, and checks that unsafe paths are rejected.
