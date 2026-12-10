#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Look up devicetree facts in a finished build. Read-only.

  dt-query.py -d <build-dir> pins <regex>     pinctrl groups whose label matches, e.g. 'i2c1_s'
  dt-query.py -d <build-dir> node <label>     one node: path, compatible, status, pinctrl, source
  dt-query.py -d <build-dir> status [regex]   every labelled node with a status, okay/disabled
  dt-query.py -d <build-dir> chosen           /chosen and /aliases

Works for every family because it reads the build outputs, not the SDK file layout:
  <build>/zephyr/zephyr.dts.pre  all pinctrl groups the SoC offers, used or not
  <build>/zephyr/zephyr.dts      the final devicetree (with overlays applied)
Pin group names differ per family (MSPM0/MSPM33: i2c1_scl_pb2, AM13: uc4_tx_sda_pico_pa0,
AM62L: board-defined such as uart0_rx_default); search with a regex.
"""
import re
import sys


def read(path):
    try:
        return open(path, encoding="utf-8", errors="replace").read()
    except OSError as e:
        sys.exit("dt-query: %s (run west build first)" % e)


def blocks(text):
    """Yield (labels, name, body, line) for every node in a dts text. Bodies are top level only."""
    for m in re.finditer(r"^[ \t]*((?:/omit-if-no-ref/\s*)?(?:[A-Za-z0-9_]+:\s*)*)([A-Za-z0-9_,@.+/-]+)\s*\{", text, re.M):
        labels = re.findall(r"([A-Za-z0-9_]+):", m.group(1))
        depth, i = 1, m.end()
        while i < len(text) and depth:
            c = text[i]
            depth += (c == "{") - (c == "}")
            i += 1
        yield labels, m.group(2), text[m.end():i - 1], text.count("\n", 0, m.start()) + 1


SRC_RE = re.compile(r"\s*/\*\s*in\s+(.*?)\s*\*/\s*$")


def own_props(body, with_src=False):
    """Properties of the node itself, not of its children.

    zephyr.dts ends each property with '/* in <file>:<line> */'; that comment is stripped and,
    with with_src, returned as the property's source."""
    out, depth = [], 0
    for line in body.splitlines():
        m = SRC_RE.search(line)
        src = m.group(1) if m else ""
        s = SRC_RE.sub("", line).strip()
        if depth == 0 and s and "{" not in s and s.endswith(";"):
            out.append((s.rstrip(";"), src) if with_src else s.rstrip(";"))
        depth += s.count("{") - s.count("}")
    return out


def users(dts):
    """Map pinctrl group label -> [(node label, status)] of nodes whose pinctrl-* lists it."""
    out = {}
    for labels, name, body, _ in blocks(dts):
        props = own_props(body)
        st = next((p.split("=", 1)[1].strip().strip('"') for p in props if p.startswith("status")), "okay")
        for p in props:
            if p.startswith("pinctrl-") and not p.startswith("pinctrl-names"):
                for ref in re.findall(r"&([A-Za-z0-9_]+)", p):
                    out.setdefault(ref, []).append((labels[0] if labels else name, st))
    return out


def pins(build, rx):
    text = read(build + "/zephyr/zephyr.dts.pre")
    who = users(read(build + "/zephyr/zephyr.dts"))
    r = re.compile(rx)
    n = 0
    for labels, name, body, _ in blocks(text):
        props = own_props(body)
        if not labels or not any(p.startswith("pinmux") or p.startswith("pinctrl-single") for p in props):
            continue
        if not any(r.search(lb) for lb in labels):
            continue
        n += 1
        flags = [p for p in props if not p.startswith("pinmux")]
        refs = who.get(labels[0], [])
        on = [u for u, s in refs if s == "okay"]
        if on:
            mark = "in use by " + ",".join(on)
        elif refs:
            mark = "ref'd by %s (disabled)" % ",".join(u for u, _ in refs)
        else:
            mark = "free"
        print("%-24s %-32s %s" % (labels[0], mark, " ".join(flags)))
    if not n:
        print("dt-query: no pinctrl group label matches %r" % rx)
    return 0 if n else 1


def find_node(text, label):
    for labels, name, body, line in blocks(text):
        if label in labels or name == label:
            return name, body, line
    return None


def node(build, label):
    text = read(build + "/zephyr/zephyr.dts")
    hit = find_node(text, label)
    if not hit:
        print("dt-query: no node %r in zephyr.dts (labels are case sensitive)" % label)
        return 1
    name, body, line = hit
    print("node: %s (zephyr.dts line %d)" % (name, line))
    # every property with the file:line that set it last (an overlay shows up here)
    for p, src in own_props(body, with_src=True):
        print("  %-48s <- %s" % (p, src or "?"))
    return 0


def status(build, rx):
    text = read(build + "/zephyr/zephyr.dts")
    r = re.compile(rx or ".")
    for labels, name, body, _ in blocks(text):
        props = own_props(body)
        st = [p for p in props if p.startswith("status")]
        if not labels or not st or not r.search(labels[0]):
            continue
        comp = next((p.split("=", 1)[1].strip() for p in props if p.startswith("compatible")), "")
        print("%-20s %-10s %s" % (labels[0], st[0].split("=", 1)[1].strip().strip('"'), comp[:60]))
    return 0


def chosen(build):
    text = read(build + "/zephyr/zephyr.dts")
    for labels, name, body, _ in blocks(text):
        if name in ("chosen", "aliases"):
            print("%s:" % name)
            for p in own_props(body):
                print("  %s" % p)
    return 0


def main(a):
    if len(a) >= 4 and a[1] == "-d":
        b, cmd, rest = a[2], a[3], a[4:]
        if cmd == "pins" and rest:
            return pins(b, rest[0])
        if cmd == "node" and rest:
            return node(b, rest[0])
        if cmd == "status":
            return status(b, rest[0] if rest else "")
        if cmd == "chosen":
            return chosen(b)
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
