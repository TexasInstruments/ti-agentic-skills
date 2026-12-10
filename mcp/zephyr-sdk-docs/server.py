#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
"""TI Zephyr SDK Documentation MCP Server.

Search and read the TI Zephyr SDK docs (texasinstruments.github.io/ti-zephyr, per SoC family, or
the copy installed with the SDK) and the Zephyr project docs (docs.zephyrproject.org, per
version), and look up Kconfig options. Runs over stdio by default: the agent starts it on demand.

Tools:
  zephyr_docs_list_sources  - sources: ti-zephyr families, local SDK docs, Zephyr versions
  zephyr_docs_search        - keyword search in one source
  zephyr_docs_read          - read a page of one source as clean text
  zephyr_kconfig            - one Kconfig option: help, type, dependencies, selects, defaults

Run:
  uv run --no-project --with-requirements requirements.txt server.py   stdio (default)
  python3 server.py            stdio, after: pip install -r requirements.txt
  python3 server.py --http     streamable HTTP on 127.0.0.1:7472

Environment (all optional):
  TI_ZEPHYR_DOCS_DEFAULT_FAMILY   family when none is given (mspm0)
  TI_ZEPHYR_DOCS_ZEPHYR_VERSION   Zephyr docs version when none is given (latest)
  TI_ZEPHYR_ROOT                  SDK install dir: enables source "local" (<root>/docs/ti-zephyr)
  TI_ZEPHYR_DOCS_MCP_HOST / _PORT HTTP bind address / port (127.0.0.1 / 7472)
  TI_ZEPHYR_DOCS_MAX_PAGES        cached pages per source (200)
"""

import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s",
                    handlers=[logging.StreamHandler(sys.stderr)])
logger = logging.getLogger("ti-zephyr-docs-mcp")

import argparse
import asyncio
import json
import math
import os as _os
import re
from collections import OrderedDict
from pathlib import Path
from typing import Any

import httpx
import snowballstemmer as _snowball
from bs4 import BeautifulSoup, NavigableString, Tag
from mcp.server.mcpserver import MCPServer

TI_BASE = "https://texasinstruments.github.io/ti-zephyr/docs/ti-zephyr"
ZEPHYR_BASE = "https://docs.zephyrproject.org"
FAMILIES = ("mspm0", "mspm33", "am13", "am62l")
SOURCES = ("ti-zephyr", "local", "zephyr")

_DEFAULT_FAMILY = _os.environ.get("TI_ZEPHYR_DOCS_DEFAULT_FAMILY", "mspm0")
_DEFAULT_ZVER = _os.environ.get("TI_ZEPHYR_DOCS_ZEPHYR_VERSION", "latest")
_HTTP_PORT = int(_os.environ.get("TI_ZEPHYR_DOCS_MCP_PORT", "7472"))
_HTTP_HOST = _os.environ.get("TI_ZEPHYR_DOCS_MCP_HOST", "127.0.0.1")
_MAX_PAGES = int(_os.environ.get("TI_ZEPHYR_DOCS_MAX_PAGES", "200"))

_PATH_SAFE_RE = re.compile(r"^[a-zA-Z0-9_.][a-zA-Z0-9_/.,\-]*$")
_ZVER_RE = re.compile(r"^(latest|\d+\.\d+\.\d+)$")
_KCONFIG_RE = re.compile(r"^(CONFIG_)?[A-Z0-9_]{1,100}$")
_MAX_QUERY_LEN = 500
_MAX_PATH_LEN = 300
_MAX_RESULTS = 20
_STEMMER = _snowball.stemmer("english")

_HTTP = httpx.AsyncClient(follow_redirects=True, timeout=60,
                          limits=httpx.Limits(max_connections=10, max_keepalive_connections=5))
_INDEXES: dict[tuple, dict[str, Any]] = {}
_KCONFIG: dict[str, dict[str, Any]] = {}
_PAGES: dict[tuple, OrderedDict] = {}
_LOCKS: dict[tuple, asyncio.Lock] = {}


def _local_root() -> Path | None:
    root = _os.environ.get("TI_ZEPHYR_ROOT", "")
    p = Path(root) / "docs" / "ti-zephyr" if root else None
    return p if p and p.is_dir() else None


def _validate(source: str | None = None, family: str | None = None, version: str | None = None,
              path: str | None = None, query: str | None = None) -> str | None:
    """Return an error string on invalid input, None when valid."""
    if source is not None and source not in SOURCES:
        return f"Invalid source {source!r}: one of {', '.join(SOURCES)}."
    if family is not None and family not in FAMILIES:
        return f"Invalid family {family!r}: one of {', '.join(FAMILIES)}."
    if version is not None and not _ZVER_RE.match(version):
        return f"Invalid version {version!r}: 'latest' or a release like '4.4.0'."
    if path is not None:
        norm = path.replace("\\", "/")
        if len(norm) > _MAX_PATH_LEN:
            return f"Path too long: max {_MAX_PATH_LEN} characters."
        if norm.startswith("/") or not _PATH_SAFE_RE.match(norm) or ".." in norm.split("/"):
            return f"Invalid path {path!r}: relative doc path only, no '..'."
    if query is not None and (not query.strip() or len(query) > _MAX_QUERY_LEN):
        return f"Query must be 1-{_MAX_QUERY_LEN} characters."
    return None


def _base(source: str, family: str, version: str) -> str:
    """URL (or local directory) that holds searchindex.js and the pages."""
    if source == "ti-zephyr":
        return f"{TI_BASE}/{family}"
    if source == "zephyr":
        return f"{ZEPHYR_BASE}/{version}"
    root = _local_root()
    if root is None:
        raise ValueError("source 'local' needs TI_ZEPHYR_ROOT set to an installed TI Zephyr SDK")
    return str(root / family)


async def _get(base: str, rel: str) -> str:
    if base.startswith("http"):
        r = await _HTTP.get(f"{base}/{rel}")
        if r.status_code == 404:
            raise FileNotFoundError(rel)
        r.raise_for_status()
        return r.text
    p = Path(base) / rel
    if not p.resolve().is_relative_to(Path(base).resolve()):  # also a symlink pointing out
        raise PermissionError(f"{rel} is outside the SDK docs")
    if not p.is_file():
        raise FileNotFoundError(rel)
    return p.read_text(encoding="utf-8", errors="replace")


async def _index(source: str, family: str, version: str) -> dict[str, Any]:
    key = (source, family if source != "zephyr" else "", version if source == "zephyr" else "")
    if key in _INDEXES:
        return _INDEXES[key]
    lock = _LOCKS.setdefault(key, asyncio.Lock())
    async with lock:
        if key not in _INDEXES:
            raw = await _get(_base(source, family, version), "searchindex.js")
            _INDEXES[key] = json.loads(raw[raw.index("(") + 1: raw.rindex(")")])
            logger.info("loaded index %s (%d pages)", key, len(_INDEXES[key]["docnames"]))
    return _INDEXES[key]


def _hits(entry: Any) -> list[int]:
    if isinstance(entry, int):
        return [entry]
    return [e[0] if isinstance(e, list) else e for e in entry]


# Pages that match many queries but are rarely the answer (upstream: half the pages are
# devicetree bindings, many are other vendors' boards). Their score is multiplied by the factor.
_DEMOTE = ((re.compile(r"^kconfig$"), 0.0),  # every CONFIG_ name: use zephyr_kconfig instead
           (re.compile(r"^build/dts/api/bindings/test/"), 0.1),
           (re.compile(r"^(releases|boards)/"), 0.4),
           (re.compile(r"^build/dts/api/bindings/"), 0.6))


def _api_objects(idx: dict[str, Any]) -> dict[str, set[int]]:
    """C API symbols (functions, structs, macros) -> pages documenting them, from 'objects'."""
    if "_api" in idx:
        return idx["_api"]
    api: dict[str, set[int]] = {}
    # Sphinx >= 7.3: {prefix: [[docindex, objtype, priority, anchor, name], ...]}
    for _prefix, entries in (idx.get("objects") or {}).items():
        for e in entries if isinstance(entries, list) else []:
            if isinstance(e, list) and len(e) >= 5 and isinstance(e[0], int):
                api.setdefault(str(e[4]).lower(), set()).add(e[0])
    idx["_api"] = api
    return api


def _search(idx: dict[str, Any], query: str, limit: int) -> list[dict[str, Any]]:
    """Sphinx-index search: stemmed query words in page text and titles, IDF weighted. Pages that
    contain more of the distinct query words rank first (coverage), titles and documented API
    symbols count extra, and test-binding, release and board pages are demoted."""
    words = list(dict.fromkeys(w for w in re.findall(r"[a-z0-9_]+", query.lower()) if len(w) > 1))[:20]
    if not words:
        return []
    n = len(idx["docnames"])
    score: dict[int, float] = {}
    matched: dict[int, set[str]] = {}
    for w in words:
        for t in {w, _STEMMER.stemWord(w)}:
            for table, weight in (("titleterms", 5.0), ("terms", 1.0)):
                docs = set(_hits(idx[table].get(t, [])))
                if not docs:
                    continue
                idf = math.log(1 + n / len(docs))
                for d in docs:
                    score[d] = score.get(d, 0.0) + weight * idf
                    matched.setdefault(d, set()).add(w)
    api = _api_objects(idx)
    joined = "_".join(words)  # "i2c write read" -> i2c_write_read
    for name, docs in api.items():
        if joined in name or all(w in name for w in words):
            for d in docs:
                score[d] = score.get(d, 0.0) + 15.0
                matched.setdefault(d, set()).update(words)
    for d in list(score):
        title = idx["titles"][d].lower()
        score[d] += sum(3.0 for w in words if w in title)
        score[d] *= (len(matched.get(d, ())) / len(words)) ** 2
        for rx, factor in _DEMOTE:
            if rx.match(idx["docnames"][d]):
                score[d] *= factor
                break
    best = sorted(score.items(), key=lambda kv: -kv[1])[:limit]
    return [{"title": idx["titles"][d], "path": idx["docnames"][d] + ".html",
             "score": round(s, 2)} for d, s in best]


def _html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for sel in ("nav", ".wy-nav-side", ".wy-nav-top", ".wy-breadcrumbs", "footer", "script",
                "style", ".sphinxsidebar", ".related", ".headerlink", "#searchbox", ".rst-footer-buttons"):
        for tag in soup.select(sel):
            tag.decompose()
    main = (soup.select_one('div[role="main"]') or soup.select_one(".document")
            or soup.select_one("article") or soup.body)
    lines: list[str] = []
    _node_to_lines(main or soup, lines)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _node_to_lines(node: Any, lines: list[str]) -> None:
    if isinstance(node, NavigableString):
        if str(node).strip():
            lines.append(str(node).rstrip())
        return
    if not isinstance(node, Tag):
        return
    tag = node.name.lower()
    if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
        lines.extend(["", "#" * int(tag[1]) + " " + node.get_text(" ", strip=True), ""])
    elif tag == "pre":
        lines.extend(["", "```", node.get_text().rstrip(), "```", ""])
    elif tag == "li":
        lines.append("- " + node.get_text(" ", strip=True))
    elif tag == "p":
        if t := node.get_text(" ", strip=True):
            lines.extend(["", t, ""])
    elif tag == "table":
        lines.append("")
        for i, row in enumerate(node.find_all("tr")):
            cells = [c.get_text(" ", strip=True) for c in row.find_all(["th", "td"])]
            lines.append("| " + " | ".join(cells) + " |")
            if i == 0:
                lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
        lines.append("")
    else:
        for child in node.children:
            _node_to_lines(child, lines)


def _strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "")


mcp = MCPServer(
    "ti-zephyr-sdk-docs",
    instructions=(
        "Search and read the TI Zephyr SDK documentation (MSPM0, MSPM33, AM13, AM62L) and the "
        "Zephyr project documentation, and look up Kconfig options. Source 'ti-zephyr' is the "
        "published TI docs per family, 'local' the docs installed with the SDK (offline), "
        "'zephyr' docs.zephyrproject.org per version (APIs, devicetree, build system). "
        "Search, then read the returned path from the same source. TI board, driver and sample "
        "pages are in 'ti-zephyr'; generic Zephyr APIs are in 'zephyr'."
    ),
)


@mcp.tool()
async def zephyr_docs_list_sources() -> str:
    """List the doc sources: ti-zephyr families, the local SDK docs (if TI_ZEPHYR_ROOT is set),
    and the Zephyr docs versions accepted."""
    local = _local_root()
    return json.dumps({
        "ti-zephyr": {"families": list(FAMILIES), "url": TI_BASE + "/<family>/",
                      "content": "TI boards, SoC drivers, samples, applications, release notes"},
        "local": ({"families": sorted(p.name for p in local.iterdir() if (p / "searchindex.js").is_file()),
                   "path": str(local)} if local else
                  "not available: set TI_ZEPHYR_ROOT to an installed TI Zephyr SDK"),
        "zephyr": {"versions": "latest, or a release such as 4.4.0", "url": ZEPHYR_BASE + "/<version>/",
                   "content": "Zephyr APIs, kernel, devicetree, Kconfig, build system, twister"},
        "defaults": {"family": _DEFAULT_FAMILY, "zephyr_version": _DEFAULT_ZVER},
    }, indent=1)


@mcp.tool()
async def zephyr_docs_search(query: str, source: str = "ti-zephyr", family: str = "",
                             version: str = "", max_results: int = 10) -> str:
    """Search one documentation source. Returns pages with title, path and score.

    query: words to look for, e.g. "unicomm i2c pins" or "gpio interrupt callback"
    source: "ti-zephyr" (TI docs, per family), "local" (SDK install), "zephyr" (upstream)
    family: mspm0, mspm33, am13, am62l (ti-zephyr and local)
    version: Zephyr docs version for source "zephyr": latest or e.g. 4.4.0
    """
    family = family or _DEFAULT_FAMILY
    version = version or _DEFAULT_ZVER
    if err := _validate(source=source, family=family, version=version, query=query):
        return err
    try:
        idx = await _index(source, family, version)
    except (FileNotFoundError, httpx.HTTPError, ValueError) as exc:
        return f"No search index for source={source} family={family} version={version}: {exc}"
    res = _search(idx, query, max(1, min(max_results, _MAX_RESULTS)))
    if not res:
        return json.dumps({"results": [], "hint": "no match; try other words or source 'zephyr'"})
    return json.dumps({"source": source, "family": family if source != "zephyr" else None,
                       "version": version if source == "zephyr" else None, "results": res}, indent=1)


@mcp.tool()
async def zephyr_docs_read(path: str, source: str = "ti-zephyr", family: str = "",
                           version: str = "", max_chars: int = 30000) -> str:
    """Read one page as clean text (headings, code blocks, tables kept).

    path: a path from zephyr_docs_search, e.g. "board_support/mspm0/index.html"
    source, family, version: the same values used for the search
    max_chars: cut the text after this many characters (default 30000)
    """
    family = family or _DEFAULT_FAMILY
    version = version or _DEFAULT_ZVER
    if err := _validate(source=source, family=family, version=version, path=path):
        return err
    key = (source, family, version)
    cache = _PAGES.setdefault(key, OrderedDict())
    if path not in cache:
        try:
            text = _html_to_text(await _get(_base(source, family, version), path))
        except FileNotFoundError:
            return f"Page not found: {path}. Use zephyr_docs_search to find valid paths."
        except (httpx.HTTPError, ValueError, PermissionError) as exc:
            return f"Cannot read {path}: {exc}"
        cache[path] = text
        if len(cache) > _MAX_PAGES:
            cache.popitem(last=False)
    text = cache[path]
    limit = max(1000, min(max_chars, 200000))
    return text if len(text) <= limit else text[:limit] + f"\n\n[cut at {limit} of {len(text)} characters]"


@mcp.tool()
async def zephyr_kconfig(name: str, version: str = "") -> str:
    """Look up one Kconfig option in the Zephyr docs: prompt, type, help, dependencies, what it
    selects and is selected by, defaults and the Kconfig file. Data from
    docs.zephyrproject.org/<version>/kconfig.json (upstream Zephyr only: options added by
    ti-zephyr or the TI fork are not there; read them in the SDK tree instead).

    name: CONFIG_I2C or I2C
    version: latest or a release like 4.4.0 (match the SDK's Zephyr version)
    """
    version = version or _DEFAULT_ZVER
    if err := _validate(version=version):
        return err
    if not _KCONFIG_RE.match(name or ""):
        return f"Invalid Kconfig name {name!r}: e.g. CONFIG_I2C or I2C."
    full = name if name.startswith("CONFIG_") else "CONFIG_" + name
    if version not in _KCONFIG:
        lock = _LOCKS.setdefault(("kconfig", version), asyncio.Lock())
        async with lock:
            if version not in _KCONFIG:
                try:
                    r = await _HTTP.get(f"{ZEPHYR_BASE}/{version}/kconfig.json", timeout=120)
                    r.raise_for_status()
                    data = r.json()
                except (httpx.HTTPError, ValueError) as exc:
                    return f"Cannot load the Kconfig database for {version}: {exc}"
                _KCONFIG[version] = {s["name"]: s for s in data.get("symbols", [])}
                _KCONFIG[version]["__meta__"] = {"zephyr_version": data.get("zephyr_version"),
                                                 "gh_base_url": data.get("gh_base_url")}
    db = _KCONFIG[version]
    sym = db.get(full)
    if not sym:
        close = sorted(k for k in db if k != "__meta__" and full[7:] in k)[:15]
        return json.dumps({"found": False, "name": full, "version": version,
                           "similar": close,
                           "hint": "not in upstream Zephyr; a TI-only option is defined in the SDK tree "
                                   "(grep -rn 'config " + full[7:] + "' ti-zephyr zephyr)"}, indent=1)
    meta = db["__meta__"]
    out = {
        "name": sym["name"], "prompt": sym.get("prompt"), "type": sym.get("type"),
        "help": sym.get("help"), "depends_on": _strip_tags(sym.get("dependencies")),
        "defaults": [_strip_tags(d) if isinstance(d, str) else d for d in sym.get("defaults", [])],
        "selects": [_strip_tags(s) for s in sym.get("selects", [])],
        "selected_by": [_strip_tags(s) for s in sym.get("selected_by", [])][:30],
        "implied_by": [_strip_tags(s) for s in sym.get("implied_by", [])][:30],
        "ranges": [_strip_tags(s) if isinstance(s, str) else s for s in sym.get("ranges", [])],
        "menupath": sym.get("menupath"),
        "defined_in": "%s:%s" % (sym.get("filename"), sym.get("linenr")),
        "source_url": "%s/blob/%s/%s#L%s" % (meta["gh_base_url"], meta["zephyr_version"] or "main",
                                             sym.get("filename"), sym.get("linenr")),
        "zephyr_version": meta["zephyr_version"],
    }
    return json.dumps(out, indent=1)


_API_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,100}$")
# "all" last: some macros (K_THREAD_STACK_DEFINE) are only in the combined index
_DOXY_SECTIONS = {"functions": 3, "typedefs": 5, "enums": 6, "enumvalues": 7, "defines": 8,
                  "classes": 1, "all": 0}
_DOXY: dict[tuple, dict[str, list[tuple[str, str]]]] = {}


async def _doxy_lookup(version: str, name: str) -> list[tuple[str, str, str]]:
    """(kind, page#anchor, header) for an exact C name, from the Doxygen search index files
    search/<section>_<n>.js, where n is the position of the first letter in that section."""
    base = f"{ZEPHYR_BASE}/{version}/doxygen/html"
    key = (version, "_letters")
    if key not in _DOXY:
        sd = (await _HTTP.get(f"{base}/search/searchdata.js")).text
        # first map only: indexSectionsWithContent {3: "abc..."}; the next one holds the labels
        m = re.search(r"indexSectionsWithContent\s*=\s*\{(.*?)\}", sd, re.S)
        _DOXY[key] = {k: [(s, "")] for k, s in re.findall(r'(\d+):\s*"([^"]*)"', m.group(1) if m else "")}
    letters = {int(k): v[0][0] for k, v in _DOXY[key].items()}
    first = name[0].lower()
    out: list[tuple[str, str, str]] = []
    for kind, sec in _DOXY_SECTIONS.items():
        if kind == "all" and out:
            break
        chars = letters.get(sec, "")
        if first not in chars:
            continue
        fkey = (version, kind, first)
        if fkey not in _DOXY:
            r = await _HTTP.get(f"{base}/search/{kind}_{chars.index(first):x}.js")
            entries: dict[str, list[tuple[str, str]]] = {}
            if r.status_code == 200:
                # ['i2c_5fwrite_5fread_48',['i2c_write_read',['../group__i2c__interface.html#ga..',1,'i2c.h']]]
                for nm, refs in re.findall(r"\['[^']*',\['([^']+)',((?:\['[^']+',\d+,'[^']*'\],?)+)", r.text):
                    for href, hdr in re.findall(r"\['\.\./([^']+)',\d+,'([^']*)'\]", refs):
                        entries.setdefault(nm, []).append((href, hdr))
            _DOXY[fkey] = entries
        for href, hdr in _DOXY[fkey].get(name, []):
            out.append((kind, href, hdr))
    return out


def _doxy_block(html: str, anchor: str) -> str:
    i = html.find(f'<a id="{anchor}"')
    if i < 0:
        return ""
    j = html.find('<a id="', i + 10)
    while j > 0 and '<h2 class="memtitle">' not in html[j: j + 300]:
        j = html.find('<a id="', j + 10)
    soup = BeautifulSoup(html[i: j if j > 0 else i + 20000], "html.parser")
    parts = []
    proto = soup.select_one(".memproto")  # the declaration table: join it into one line
    if proto:
        parts.append(re.sub(r"\s+", " ", proto.get_text(" ")).replace(" ,", ",").replace("( ", "(")
                     .replace(" )", ")").strip())
        proto.decompose()
    for t in soup.select(".memtitle"):
        t.decompose()
    doc = soup.select_one(".memdoc") or soup
    lines: list[str] = []
    _node_to_lines(doc, lines)
    parts.append(re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip())
    return "\n\n".join(p for p in parts if p)


@mcp.tool()
async def zephyr_api(name: str, version: str = "") -> str:
    """Look up a Zephyr C API name (function, macro, struct, typedef, enum) in the Zephyr API
    reference (Doxygen) and return its signature and documentation: parameters, return values.

    name: exact C name, e.g. i2c_write_read_dt, gpio_pin_configure_dt, K_THREAD_STACK_DEFINE,
          struct name spi_config
    version: latest or a release like 4.4.0 (match the SDK's Zephyr version)
    """
    version = version or _DEFAULT_ZVER
    if err := _validate(version=version):
        return err
    if not _API_RE.match(name or ""):
        return f"Invalid name {name!r}: an exact C identifier."
    try:
        hits = await _doxy_lookup(version, name)
    except httpx.HTTPError as exc:
        return f"Cannot load the API index for {version}: {exc}"
    if not hits:
        return json.dumps({"found": False, "name": name, "version": version,
                           "hint": "not in the Zephyr API reference; search with zephyr_docs_search "
                                   "source=zephyr, or grep the SDK headers (zephyr/include)"}, indent=1)
    out = []
    for kind, href, hdr in hits[:3]:
        page, _, anchor = href.partition("#")
        url = f"{ZEPHYR_BASE}/{version}/doxygen/html/{page}"
        try:
            r = await _HTTP.get(url)
            r.raise_for_status()
            if anchor:
                block = _doxy_block(r.text, anchor)
            else:  # a struct page: its description and fields, without the Doxygen header
                soup = BeautifulSoup(r.text, "html.parser")
                main = soup.select_one("div.contents") or soup.body
                lines: list[str] = []
                _node_to_lines(main or soup, lines)
                block = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
        except httpx.HTTPError as exc:
            block = f"(cannot read {url}: {exc})"
        out.append({"kind": kind, "header": hdr, "url": f"{url}#{anchor}" if anchor else url,
                    "doc": block[:6000] or "(no documentation block found on the page)"})
    return json.dumps({"name": name, "version": version, "results": out}, indent=1)


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="TI Zephyr SDK Docs MCP Server")
    p.add_argument("--http", metavar="PORT", type=int, nargs="?", const=_HTTP_PORT,
                   help="Run as HTTP server on PORT (default TI_ZEPHYR_DOCS_MCP_PORT or 7472).")
    return p.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    if args.http:
        logger.info("TI Zephyr SDK Docs MCP -- HTTP mode, port %d", args.http)
        asyncio.run(mcp.run_streamable_http_async(host=_HTTP_HOST, port=args.http))
    else:
        asyncio.run(mcp.run_stdio_async())
