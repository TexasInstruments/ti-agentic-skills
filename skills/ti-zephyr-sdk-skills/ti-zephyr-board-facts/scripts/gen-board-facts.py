#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Generate the per-board knowledge base for a TI Zephyr board. Reads only; writes two files.

  gen-board-facts.py -b <board-target> [--build-dir DIR] [--out-dir DIR] [--no-build]

Builds the TI hello sample once for the board (pristine, into --build-dir, default
.claude/ti-zephyr-facts/build-<board>) unless --no-build is given and that build exists (it must be for the same board), then writes
<out-dir>/<board>.md and <board>.json (default out-dir .claude/ti-zephyr-facts). Facts come from
the build and the SDK tree, never from memory:
  board YAML        name, RAM/flash, supported features      (zephyr/boards/.../<board>.yaml)
  zephyr.dts        SoC/CPU, memories, chosen nodes, aliases, every peripheral node with status,
                    compatible and pin groups (parsed with Zephyr's edtlib, as the build does)
  .config           Kconfig defaults of the board (drivers on by default, clock, console)
  runners.yaml      flash/debug runner and OpenOCD config
  tree              TI samples/tests that list this board in platform_allow
Needs the workspace venv active (west, and ZEPHYR_BASE for the devicetree package).
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import zephyr_build  # noqa: E402  (vendored next to this script)


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def workspace():
    """Workspace root and type from ti-zephyr-env.sh."""
    r = sh(["bash", "-c", '. "$1" >/dev/null && printf "%s\\n%s\\n%s\\n%s" "$TI_ZEPHYR_ROOT" '
            '"$TI_ZEPHYR_TYPE" "$TI_ZEPHYR_VERSION" "$TI_ZEPHYR_BASE_VER"', "_",
            os.path.join(here, "ti-zephyr-env.sh")])
    if r.returncode:
        sys.exit("gen-board-facts: %s" % (r.stderr.strip() or "no workspace found"))
    root, kind, ver, zver = (r.stdout.splitlines() + ["", "", "", ""])[:4]
    return root, kind, ver, zver


def hello_app(root):
    for name in ("hello_ti", "hello_world"):
        p = os.path.join(root, "ti-zephyr", "samples", name)
        if os.path.isdir(p):
            return p
    sys.exit("gen-board-facts: no TI hello sample under %s/ti-zephyr/samples" % root)


def build(board, app, bdir):
    print("building %s for %s into %s ..." % (os.path.basename(app), board, bdir), file=sys.stderr)
    r = sh(["west", "build", "-p", "always", "-b", board, app, "-d", bdir])
    if r.returncode:
        tail = "\n".join((r.stdout + r.stderr).splitlines()[-15:])
        sys.exit("gen-board-facts: build failed:\n%s" % tail)


def board_yaml(root, board):
    """The board's twister YAML: zephyr/boards/**/<identifier>.yaml with identifier == target."""
    want = board.split("/")[0]
    for f in glob.glob(os.path.join(root, "zephyr", "boards", "**", "*.yaml"), recursive=True):
        try:
            text = open(f, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^identifier:\s*(\S+)", text, re.M)
        if not m:
            continue
        ident = m.group(1)
        if ident == board or (ident.split("/")[0] == want and "/" not in board):
            out = {"file": os.path.relpath(f, root)}
            for key in ("identifier", "name", "arch", "ram", "flash", "vendor"):
                km = re.search(r"^%s:\s*(.+)$" % key, text, re.M)
                if km:
                    out[key] = km.group(1).strip()
            # "supported:" followed by "  - item" lines, until the next top-level key
            sup, on = [], False
            for line in text.splitlines():
                if re.match(r"^supported:\s*$", line):
                    on = True
                elif on and re.match(r"^\s+-\s*\S", line):
                    sup.append(line.split("-", 1)[1].strip())
                elif on and line.strip():
                    break
            out["supported"] = sup
            return out
    return {}


def regs(node):
    return [{"addr": hex(r.addr) if r.addr is not None else None,
             "size": r.size} for r in node.regs]


def pinctrl_groups(node):
    out = []
    for pc in getattr(node, "pinctrls", []):
        for c in pc.conf_nodes:
            out.append(c.labels[0] if c.labels else c.name)
    return out


def dt_facts(edt):
    facts = {"chosen": {}, "aliases": {}, "cpus": [], "memories": [], "peripherals": []}
    for k, n in edt.chosen_nodes.items():
        facts["chosen"][k] = (n.labels[0] if n.labels else n.path)
    alias = edt._dt.get_node("/aliases") if edt._dt.has_node("/aliases") else None
    if alias:
        for name, prop in alias.props.items():
            facts["aliases"][name] = prop.to_path().path if hasattr(prop, "to_path") else str(prop.value)
    # pin group nodes (children of a pinctrl controller) are not peripherals
    pin_nodes = set()
    for n in edt.nodes:
        if n.compats and "pinctrl" in n.compats[0]:
            pin_nodes.update(c.path for c in n.children.values())
            for c in n.children.values():
                pin_nodes.update(g.path for g in c.children.values())
    for n in edt.nodes:
        if n.path.startswith("/cpus/cpu@"):
            facts["cpus"].append({"path": n.path, "compatible": n.compats})
        elif n.compats and n.compats[0] in ("mmio-sram", "soc-nv-flash") or \
                (n.name.startswith("memory@") and n.regs):
            facts["memories"].append({"label": n.labels[0] if n.labels else n.name,
                                      "compatible": n.compats[0] if n.compats else "",
                                      "regs": regs(n)})
        # a peripheral: labelled, has a compatible and a register address, is not a pin group.
        # MCU peripherals sit under /soc, AM62L ones directly under /; do not rely on the path.
        elif n.labels and n.compats and n.regs and n.path not in pin_nodes and \
                not n.path.startswith("/cpus") and "partition" not in n.path:
            facts["peripherals"].append({
                "label": n.labels[0], "path": n.path, "compatible": n.compats[0],
                "status": n.status, "pins": pinctrl_groups(n)})
    facts["peripherals"].sort(key=lambda p: (p["status"] != "okay", p["label"]))
    return facts


def kconfig(bdir):
    keep = re.compile(r"^CONFIG_(SOC|SOC_SERIES|SOC_FAMILY|BOARD|BOARD_TARGET|SYS_CLOCK_HW_CYCLES_PER_SEC|"
                      r"FLASH_SIZE|SRAM_SIZE|CPU_CORTEX_M\w*|ARMV\w+|FPU|CPU_HAS_FPU|GPIO|SERIAL|"
                      r"UART_CONSOLE|CONSOLE|PINCTRL|CLOCK_CONTROL|ARM_MPU|XIP)=(.*)$")
    out = {}
    for line in open(os.path.join(bdir, "zephyr", ".config"), encoding="utf-8"):
        m = keep.match(line.strip())
        if m:
            out["CONFIG_" + m.group(1)] = m.group(2).strip('"')
    return out


def runners(bdir):
    out = {}
    try:
        text = open(os.path.join(bdir, "zephyr", "runners.yaml"), encoding="utf-8").read()
    except OSError:
        return out
    for key in ("flash-runner", "debug-runner"):
        m = re.search(r"^%s:\s*(\S+)" % key, text, re.M)
        if m:
            out[key] = m.group(1)
    cfg = re.findall(r"--config=(\S+?)['\"]?$", text, re.M)
    if cfg:
        out["openocd-config"] = sorted(set(os.path.basename(c) for c in cfg))
    return out


def tests_for(root, board):
    """TI samples and tests whose sample.yaml/testcase.yaml lists this board in platform_allow."""
    base = board.split("/")[0]
    hits = []
    for f in glob.glob(os.path.join(root, "ti-zephyr", "**", "*.yaml"), recursive=True):
        if os.path.basename(f) not in ("sample.yaml", "testcase.yaml"):
            continue
        try:
            text = open(f, encoding="utf-8").read()
        except OSError:
            continue
        if re.search(r"^\s*-\s*%s(\s|/|$)" % re.escape(base), text, re.M) or \
                re.search(r"platform_allow:.*\b%s\b" % re.escape(base), text):
            hits.append(os.path.relpath(os.path.dirname(f), root))
    return sorted(set(hits))


def size(n):
    if not n:
        return "?"
    return "%d KB" % (n // 1024) if n % (1024 * 1024) else "%d MB" % (n // (1024 * 1024))


def markdown(d):
    L = []
    m, y = d["meta"], d["board_yaml"]
    L.append("# %s (`%s`)" % (y.get("name", m["board"]), m["board"]))
    L.append("")
    L.append("Generated %s by gen-board-facts.py from `%s` (%s, SDK %s, Zephyr %s). Do not edit;"
             " re-run the generator." % (m["generated"], m["workspace"], m["workspace_type"],
                                         m["sdk_version"] or "?", m["zephyr_version"]))
    L.append("")
    L.append("## Board")
    L.append("")
    L.append("| Fact | Value | Source |")
    L.append("|---|---|---|")
    L.append("| SoC | %s | .config |" % d["kconfig"].get("CONFIG_SOC", "?"))
    L.append("| CPU | %s | devicetree |" % ", ".join(c["compatible"][0] for c in d["dt"]["cpus"] if c["compatible"]))
    kb = lambda v: ("%s KB" % v) if v else "not set"  # noqa: E731
    L.append("| RAM / flash for twister (board YAML; real sizes under Memories) | %s / %s | %s |"
             % (kb(y.get("ram")), kb(y.get("flash")), y.get("file", "")))
    L.append("| FPU | %s | .config CONFIG_CPU_HAS_FPU |" % ("yes" if d["kconfig"].get("CONFIG_CPU_HAS_FPU") == "y" else "no"))
    L.append("| System clock | %s Hz | .config |" % d["kconfig"].get("CONFIG_SYS_CLOCK_HW_CYCLES_PER_SEC", "?"))
    L.append("| Console | %s | /chosen zephyr,console |" % d["dt"]["chosen"].get("zephyr,console", "?"))
    L.append("| Flash runner | %s | runners.yaml |" % d["runners"].get("flash-runner", "?"))
    if d["runners"].get("openocd-config"):
        L.append("| OpenOCD config | %s | runners.yaml |" % ", ".join(d["runners"]["openocd-config"]))
    L.append("")
    L.append("Supported features (board YAML, used by twister): %s" % (", ".join(y.get("supported", [])) or "none listed"))
    L.append("")
    L.append("## Memories")
    L.append("")
    for mem in d["dt"]["memories"]:
        r = mem["regs"][0] if mem["regs"] else {}
        L.append("- `%s` (%s): %s at %s" % (mem["label"], mem["compatible"], size(r.get("size")), r.get("addr")))
    L.append("")
    L.append("## Chosen and aliases")
    L.append("")
    for k, v in sorted(d["dt"]["chosen"].items()):
        L.append("- chosen `%s` = `%s`" % (k, v))
    for k, v in sorted(d["dt"]["aliases"].items()):
        L.append("- alias `%s` = `%s`" % (k, v))
    L.append("")
    L.append("## Peripherals (devicetree, default build)")
    L.append("")
    L.append("`okay` = on by default; `disabled` = present, enable with an overlay. Pin groups are the "
             "board's defaults (pinctrl-0).")
    L.append("")
    L.append("| Label | Status | Compatible | Default pins |")
    L.append("|---|---|---|---|")
    for p in d["dt"]["peripherals"]:
        L.append("| `%s` | %s | `%s` | %s |" % (p["label"], p["status"], p["compatible"], " ".join(p["pins"]) or ""))
    L.append("")
    L.append("## Kconfig defaults of the board")
    L.append("")
    for k, v in sorted(d["kconfig"].items()):
        L.append("- `%s=%s`" % (k, v))
    L.append("")
    L.append("## TI samples and tests that list this board")
    L.append("")
    for t in d["tests"] or ["none found"]:
        L.append("- `%s`" % t)
    L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-b", "--board", required=True)
    ap.add_argument("--out-dir", default=os.path.join(".claude", "ti-zephyr-facts"))
    ap.add_argument("--build-dir")
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    stem = a.board.replace("/", "_")
    bdir = a.build_dir or os.path.join(a.out_dir, "build-" + stem)
    root, kind, ver, zver = workspace()
    reuse = a.no_build and os.path.isfile(os.path.join(bdir, "zephyr", "zephyr.dts"))
    if reuse and not zephyr_build.same_board(a.board, zephyr_build.build_board(bdir)):
        sys.exit("gen-board-facts: %s was built for %s, not %s; drop --no-build or pick its build dir"
                 % (bdir, zephyr_build.build_board(bdir) or "an unknown board", a.board))
    if not reuse:
        build(a.board, hello_app(root), bdir)
    edt = zephyr_build.load_edt(root, bdir)
    d = {
        "meta": {"generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                 "generator": "gen-board-facts.py", "board": a.board, "workspace": root,
                 "workspace_type": kind, "sdk_version": ver, "zephyr_version": zver,
                 "build_dir": os.path.abspath(bdir)},
        "board_yaml": board_yaml(root, a.board),
        "dt": dt_facts(edt),
        "kconfig": kconfig(bdir),
        "runners": runners(bdir),
        "tests": tests_for(root, a.board),
    }
    os.makedirs(a.out_dir, exist_ok=True)
    md, js = (os.path.join(a.out_dir, stem + ext) for ext in (".md", ".json"))
    with open(js, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    with open(md, "w", encoding="utf-8") as f:
        f.write(markdown(d))
    print(md)
    print(js)
    return 0


if __name__ == "__main__":
    sys.exit(main())
