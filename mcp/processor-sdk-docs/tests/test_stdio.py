#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
"""Start server.py over stdio, list tools, then search and read a live page.

Usage: python3 tests/test_stdio.py [launcher ...]   e.g. 'uv run' or a venv python
The launcher defaults to the current Python; server.py is appended to it.
Needs internet access to software-dl.ti.com. Exits non-zero on any failure.
"""
import json
import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent / "server.py"
TOOLS = {
    "ti_processor_sdk_docs_list_variants",
    "ti_processor_sdk_docs_list_versions",
    "ti_processor_sdk_docs_list_downloads",
    "ti_processor_sdk_docs_search",
    "ti_processor_sdk_docs_read",
    "ti_processor_sdk_docs_list_assets",
    "ti_processor_sdk_docs_get_asset",
}
ARGS = {"device": "AM62X", "os": "linux", "version": "latest"}


def main() -> int:
    launcher = sys.argv[1:] or [sys.executable]
    p = subprocess.Popen([*launcher, str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True)
    n = 0

    def rpc(method, params=None, notify=False):
        nonlocal n
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            n += 1
            msg["id"] = n
        p.stdin.write(json.dumps(msg) + "\n")
        p.stdin.flush()
        if notify:
            return None
        line = p.stdout.readline()
        if not line:
            raise SystemExit(f"server exited before answering {method}")
        return json.loads(line)  # a non-JSON line on stdout fails here

    def call(name, **kw):
        r = rpc("tools/call", {"name": name, "arguments": {**ARGS, **kw}})["result"]
        if r.get("isError"):
            raise SystemExit(f"{name} returned an error: {r}")
        return r["content"][0]["text"]

    try:
        rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                           "clientInfo": {"name": "test", "version": "0"}})
        rpc("notifications/initialized", notify=True)
        have = {t["name"] for t in rpc("tools/list")["result"]["tools"]}
        if have != TOOLS:
            raise SystemExit(f"tool mismatch: extra={have - TOOLS} missing={TOOLS - have}")
        print(f"tools OK ({len(have)})")

        hits = json.loads(call("ti_processor_sdk_docs_search", query="release notes", max_results=3))
        if not hits:
            raise SystemExit("search returned no pages")
        print(f"search OK: {hits[0]['path']}")

        page = call("ti_processor_sdk_docs_read", path=hits[0]["path"])
        if len(page) < 500:
            raise SystemExit(f"read returned too little text: {page[:200]!r}")
        print(f"read OK: {len(page)} chars")

        for bad in ("../index.html", "a/../../b.html", "/etc/passwd"):
            out = call("ti_processor_sdk_docs_read", path=bad)
            if not out.startswith("Invalid path"):
                raise SystemExit(f"path {bad!r} was not rejected: {out[:120]!r}")
        print("path validation OK")
    finally:
        p.kill()
    print("stdio test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
