#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Summarize the flash and RAM use of a Zephyr build. Reads only (may run the report targets).

  fp-summary.py -d <build-dir> [-n N] [--json]

Prints the memory regions (used / size, from the linker map of the build), then for ROM and RAM the
N largest modules (directories two levels deep: kernel, drivers/serial, lib/libc, the app, ...) and
the N largest symbols. Data comes from <build-dir>/rom.json and ram.json; if they are missing or
older than zephyr.elf, `west build -d <build-dir> -t rom_report` / `ram_report` is run first.
If the link failed ("region `FLASH' overflowed"), there is no zephyr.elf: the largest input
sections are read from zephyr/zephyr_pre0.map instead.
"""
import argparse
import json
import os
import re
import subprocess
import sys


def ensure_report(bdir, kind):
    js = os.path.join(bdir, kind + ".json")
    elf = os.path.join(bdir, "zephyr", "zephyr.elf")
    if not os.path.isfile(elf):
        sys.exit("fp-summary: %s has no zephyr/zephyr.elf; build first" % bdir)
    if not os.path.isfile(js) or os.path.getmtime(js) < os.path.getmtime(elf):
        r = subprocess.run(["west", "build", "-d", bdir, "-t", kind + "_report"],
                           capture_output=True, text=True)
        if r.returncode or not os.path.isfile(js):
            sys.exit("fp-summary: west build -t %s_report failed:\n%s"
                     % (kind, "\n".join((r.stdout + r.stderr).splitlines()[-10:])))
    with open(js, encoding="utf-8") as f:
        return json.load(f)


def regions(bdir):
    """Memory regions from zephyr.map: 'Memory Configuration' gives sizes; used comes from the
    linker's own summary, which ninja prints but does not store, so recompute from the ELF."""
    out = []
    mp = os.path.join(bdir, "zephyr", "zephyr.map")
    try:
        text = open(mp, encoding="utf-8", errors="replace").read()
    except OSError:
        return out
    m = re.search(r"Memory Configuration\s*\n\s*Name\s+Origin\s+Length.*?\n(.*?)\n\s*\n", text, re.S)
    if not m:
        return out
    for line in m.group(1).splitlines():
        f = line.split()
        if len(f) >= 3 and f[0] != "*default*":
            out.append({"name": f[0], "origin": int(f[1], 16), "length": int(f[2], 16)})
    return out


def used_by_region(bdir, regs):
    """Sum allocated sections of the ELF per region by load (flash) and run (RAM) address."""
    r = subprocess.run(["bash", "-c", 'ls "$1"/CMakeCache.txt >/dev/null && sed -n "s/^CMAKE_OBJDUMP:FILEPATH=//p" "$1/CMakeCache.txt"', "_", bdir],
                       capture_output=True, text=True)
    objdump = r.stdout.strip() or "objdump"
    r = subprocess.run([objdump, "-h", os.path.join(bdir, "zephyr", "zephyr.elf")],
                       capture_output=True, text=True)
    used = {g["name"]: 0 for g in regs}
    lines = r.stdout.splitlines()
    for i, line in enumerate(lines):
        f = line.split()
        if len(f) >= 6 and f[0].isdigit():
            size, vma, lma = int(f[2], 16), int(f[3], 16), int(f[4], 16)
            flags = lines[i + 1] if i + 1 < len(lines) else ""
            if "ALLOC" not in flags or size == 0:
                continue
            for g in regs:
                lo, hi = g["origin"], g["origin"] + g["length"]
                if "LOAD" in flags and lo <= lma < hi:
                    used[g["name"]] += size
                elif lo <= vma < hi and lma != vma and not (lo <= lma < hi):
                    used[g["name"]] += size  # RAM copy of initialized data, or bss
                elif lo <= vma < hi and "LOAD" not in flags:
                    used[g["name"]] += size
    return used


def map_sections(mapfile):
    """Input sections from a GNU ld map: (size, section, object). Used when the link failed
    (region overflowed): then only zephyr_pre0.map exists, no zephyr.elf and no rom.json."""
    out = []
    lines = open(mapfile, encoding="utf-8", errors="replace").read().splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("Linker script and memory map")), 0)
    sec = None
    for line in lines[start:]:
        m = re.match(r"^ (\.\S+)\s*$", line)  # long section name, address on the next line
        if m:
            sec = m.group(1)
            continue
        m = re.match(r"^ (\.\S+)?\s+0x[0-9a-f]+\s+0x([0-9a-f]+)\s+(\S.*)$", line)
        if m and (m.group(1) or sec):
            size, name = int(m.group(2), 16), m.group(1) or sec
            # debug info and notes are not loaded on the target
            if size and not re.match(r"\.(debug|comment|ARM\.attributes|note|stab)", name):
                out.append((size, name, m.group(3).strip()))
        sec = None
    return sorted(out, key=lambda t: -t[0])


def overflow(bdir, n):
    log_hint = "the build output"
    mp = os.path.join(bdir, "zephyr", "zephyr_pre0.map")
    if not os.path.isfile(mp):
        sys.exit("fp-summary: no zephyr.elf and no zephyr/zephyr_pre0.map in %s; build first" % bdir)
    print("Link failed (no zephyr.elf); reading %s." % os.path.relpath(mp))
    print("The overflow size is in %s: \"region `FLASH' overflowed by N bytes\"." % log_hint)
    print("Largest input sections (size, ROM/RAM by section name, section, object):")
    for size, sec, obj in map_sections(mp)[:n]:
        kind = "RAM" if re.match(r"\.(bss|noinit)", sec) else "ROM+RAM" if sec.startswith(".data") else "ROM"
        obj = re.sub(r"^.*/lib/gcc/.*?/lib/", "<toolchain>/", obj)  # libc.a etc.
        print("  %7d B  %-7s %-40s %s" % (size, kind, sec, obj))
    return 0


def leaves(node, path=()):
    kids = node.get("children") or []
    if not kids:
        yield path, node
    for c in kids:
        yield from leaves(c, path + (c["name"],))


def modules(tree, depth=2):
    acc = {}
    for path, leaf in leaves(tree):
        p = list(path[:-1])  # drop the symbol name
        if p and p[0] in ("ZEPHYR_BASE", "WORKSPACE", "OUTPUT_DIR"):
            key = "/".join(p[:1 + depth])
        elif p and p[0] == "(no paths)":
            key = "(no paths: toolchain libs, libgcc)"
        else:
            key = "/".join(p[:depth + 1]) or "(other)"
        acc[key] = acc.get(key, 0) + leaf.get("size", 0)
    return sorted(acc.items(), key=lambda kv: -kv[1])


def symbols(tree):
    out = [(leaf["name"], leaf.get("size", 0), "/".join(path[:-1][-2:]))
           for path, leaf in leaves(tree) if leaf.get("size")]
    return sorted(out, key=lambda t: -t[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-d", "--build-dir", default="build")
    ap.add_argument("-n", type=int, default=12)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.isfile(os.path.join(a.build_dir, "zephyr", "zephyr.elf")):
        return overflow(a.build_dir, a.n)
    rom, ram = ensure_report(a.build_dir, "rom"), ensure_report(a.build_dir, "ram")
    regs = regions(a.build_dir)
    used = used_by_region(a.build_dir, regs) if regs else {}
    res = {"regions": [dict(g, used=used.get(g["name"], 0)) for g in regs],
           "rom_total": rom["total_size"], "ram_total": ram["total_size"],
           "rom_modules": modules(rom["symbols"])[:a.n], "ram_modules": modules(ram["symbols"])[:a.n],
           "rom_symbols": symbols(rom["symbols"])[:a.n], "ram_symbols": symbols(ram["symbols"])[:a.n]}
    if a.json:
        json.dump(res, sys.stdout, indent=1)
        print()
        return 0
    print("Memory regions (linker map; used = allocated ELF sections, within a few bytes of the"
          " linker's own 'Memory region' table):")
    seen = []
    for g in res["regions"]:
        if not g["length"]:
            continue
        lo, hi = g["origin"], g["origin"] + g["length"]
        alias = next((s["name"] for s in seen if s["origin"] <= lo and hi <= s["origin"] + s["length"]), None)
        if alias:  # e.g. AM13 SRAM012 is the same memory as RAM; do not count it twice
            print("  %-10s within %s (same memory)" % (g["name"], alias))
            continue
        seen.append(g)
        print("  %-10s %8d B of %8d B  %5.1f%%" % (g["name"], g["used"], g["length"],
                                                  100.0 * g["used"] / g["length"]))
    for kind in ("rom", "ram"):
        total = res[kind + "_total"]
        print("\n%s total %d B. Largest modules:" % (kind.upper(), total))
        for k, v in res[kind + "_modules"]:
            print("  %7d B %5.1f%%  %s" % (v, 100.0 * v / total if total else 0, k))
        print("%s largest symbols:" % kind.upper())
        for name, v, where in res[kind + "_symbols"]:
            print("  %7d B  %-36s %s" % (v, name, where))
    return 0


if __name__ == "__main__":
    sys.exit(main())
