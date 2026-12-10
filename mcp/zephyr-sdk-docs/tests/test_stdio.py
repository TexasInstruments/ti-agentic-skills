#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
"""Start server.py over stdio, list tools, then search and read live pages and look up Kconfig.

Usage: python3 tests/test_stdio.py [launcher ...]   e.g. 'uv run' or a venv python
The launcher defaults to the current Python; server.py is appended to it.
Needs internet access to texasinstruments.github.io and docs.zephyrproject.org.
With TI_ZEPHYR_ROOT set to an installed SDK, the "local" source is tested too.
Exits non-zero on any failure.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent / "server.py"
TOOLS = {"zephyr_docs_list_sources", "zephyr_docs_search", "zephyr_docs_read", "zephyr_kconfig",
         "zephyr_api"}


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
        return json.loads(line)

    def call(tool, **kw):
        r = rpc("tools/call", {"name": tool, "arguments": kw})["result"]
        if r.get("isError"):
            raise SystemExit(f"{tool} returned an error: {r}")
        return r["content"][0]["text"]

    def check(cond, what):
        if not cond:
            raise SystemExit("FAIL: " + what)
        print("ok  " + what)

    try:
        rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                           "clientInfo": {"name": "test", "version": "0"}})
        rpc("notifications/initialized", notify=True)
        have = {t["name"] for t in rpc("tools/list")["result"]["tools"]}
        check(have == TOOLS, f"tools {sorted(have)}")

        src = json.loads(call("zephyr_docs_list_sources"))
        check("mspm33" in src["ti-zephyr"]["families"], "list_sources names the families")

        res = json.loads(call("zephyr_docs_search", query="unicomm i2c", family="mspm33"))["results"]
        check(res and any("i2c" in r["path"].lower() for r in res),
              f"ti-zephyr search finds an I2C page ({res[0]['path'] if res else '-'})")
        text = call("zephyr_docs_read", path=res[0]["path"], family="mspm33")
        check(len(text) > 200 and "Page not found" not in text, f"read {res[0]['path']} ({len(text)} chars)")

        res = json.loads(call("zephyr_docs_search", query="gpio interrupt callback", source="zephyr",
                              version="4.4.0"))["results"]
        check(bool(res), f"zephyr 4.4.0 search ({res[0]['path'] if res else '-'})")

        kc = json.loads(call("zephyr_kconfig", name="STACK_SENTINEL", version="4.4.0"))
        check(kc.get("type") == "bool" and "MULTITHREADING" in kc.get("depends_on", ""),
              "kconfig STACK_SENTINEL: bool, depends on MULTITHREADING")
        kc = json.loads(call("zephyr_kconfig", name="CONFIG_NOT_A_REAL_OPTION_XYZ", version="4.4.0"))
        check(kc.get("found") is False, "kconfig unknown option reports found=false")

        api = json.loads(call("zephyr_api", name="i2c_write_read_dt", version="4.4.0"))
        check("i2c_write_read_dt (" in api["results"][0]["doc"], "api i2c_write_read_dt has its signature")
        api = json.loads(call("zephyr_api", name="K_THREAD_STACK_DEFINE", version="4.4.0"))
        check(api["results"][0]["header"] == "thread_stack.h", "api finds the macro K_THREAD_STACK_DEFINE")

        check("Invalid path" in call("zephyr_docs_read", path="../etc/passwd"), "read rejects '..'")
        check("Invalid source" in call("zephyr_docs_search", query="x", source="web"), "bad source rejected")
        check("Page not found" in call("zephyr_docs_read", path="no/such/page.html"), "missing page reported")

        if os.environ.get("TI_ZEPHYR_ROOT"):
            fam = next(iter(json.loads(call("zephyr_docs_list_sources"))["local"]["families"]), None)
            res = json.loads(call("zephyr_docs_search", query="flash", source="local", family=fam))["results"]
            check(bool(res), f"local {fam} search ({res[0]['path'] if res else '-'})")
            check(len(call("zephyr_docs_read", path=res[0]["path"], source="local", family=fam)) > 200,
                  "local read")
    finally:
        p.terminate()
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
