#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Summarize a twister run from its twister.json. Read-only.

  twister-summary.py [<out-dir>]     default: twister-out

Prints counts per status, then every suite that did not pass or build, with its reason and the
log to read (build.log for build errors, handler.log/device.log for run failures).
"""
import collections
import json
import os
import sys

GOOD = ("passed", "skipped", "filtered", "not run")


def main(argv):
    out = argv[1] if len(argv) > 1 else "twister-out"
    path = os.path.join(out, "twister.json")
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit("twister-summary: %s" % e)
    suites = data.get("testsuites", [])
    counts = collections.Counter(s.get("status", "?") for s in suites)
    print("%s: %d suites: %s" % (path, len(suites),
                                  ", ".join("%s %d" % kv for kv in sorted(counts.items()))))
    bad = 0
    for s in suites:
        st = s.get("status", "?")
        if st in GOOD:
            continue
        bad += 1
        d = os.path.join(out, s.get("platform", "").replace("/", "_"),
                         (s.get("toolchain") or "").replace("/", "_"),
                         s.get("path", "").lstrip("./"), s.get("name", ""))
        print("\n%s  %s on %s" % (st.upper(), s.get("name"), s.get("platform")))
        if s.get("reason"):
            print("  reason: %s" % s["reason"])
        for tc in s.get("testcases", []):
            if tc.get("status") not in GOOD:
                print("  case %s: %s %s" % (tc.get("identifier"), tc.get("status"), tc.get("reason") or ""))
        logs = [f for f in ("build.log", "handler.log", "device.log") if os.path.isfile(os.path.join(d, f))]
        if logs:
            print("  logs: %s" % ", ".join(os.path.join(d, f) for f in logs))
        else:
            print("  logs: not found under %s; search: find %s -name build.log -path '*%s*'"
                  % (d, out, s.get("name", "")))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
