#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Explain why Kconfig options did not take effect. Read-only.

  kconfig-why.py <build-log>                 summarize the Kconfig warnings of a build log
  kconfig-why.py -d <build-dir> CONFIG_X...  show the final value of options in a build

Zephyr stops the build on Kconfig warnings ("Aborting due to Kconfig warnings"). Each warning is
one of three kinds; this prints one line per option with the kind and what to do:
  undefined   the symbol does not exist (typo, wrong Zephyr version, or a driver not in this tree)
  dependency  the symbol exists but a dependency is off; the =n terms are listed. CPU_HAS_*,
              SOC_*, HAS_* and DT_HAS_* terms are facts of the board or devicetree: no prj.conf
              line can turn them on.
  other       printed as is
"""
import re
import sys

# Dependencies that come from the hardware or the devicetree, not from prj.conf.
HW_PREFIXES = ("CPU_HAS_", "SOC_", "HAS_", "DT_HAS_", "ARCH_HAS_", "BOARD_")


def warnings(text):
    """Yield (kind, symbol, detail) for every Kconfig warning in a build log."""
    # warnings wrap over several lines; join each one into a single string
    text = text.replace("\r", "")
    # a warning ends at a blank line, an error, or the next line holding another warning
    for m in re.finditer(r"(?:^|\n)([^\n]*?warning: .*?)(?=\n\n|\nerror:|\n[^\n]*?warning: |\Z)",
                         text, re.S):
        w = " ".join(m.group(1).split())
        u = re.search(r"(\S+:\d+): warning: attempt to assign the value '([^']*)' to the undefined symbol (\w+)", w)
        if u:
            yield "undefined", u.group(3), "%s sets it to %s" % (u.group(1), u.group(2))
            continue
        d = re.search(r"warning: (\w+) \(defined at .*?\) was assigned the value '([^']*)' but got the value '([^']*)'", w)
        if d:
            deps = ""
            dm = re.search(r"Check these unsatisfied dependencies: (.*?) \(=n\)\. See", w)
            if dm:
                deps = dm.group(1)
            yield "dependency", d.group(1), (d.group(2), d.group(3), deps)
            continue
        yield "other", "", w


def off_terms(deps):
    """Symbols named in a dependency expression (each is =n or the whole term is false)."""
    seen = []
    for s in re.findall(r"\b[A-Z][A-Z0-9_]+\b", deps):
        if s not in seen:
            seen.append(s)
    return seen


def explain(log):
    try:
        text = open(log, encoding="utf-8", errors="replace").read()
    except OSError as e:
        sys.exit("kconfig-why: %s" % e)
    found = 0
    for kind, sym, det in warnings(text):
        found += 1
        if kind == "undefined":
            print("CONFIG_%s: undefined symbol (%s)." % (sym, det))
            print("    Fix: check the spelling; search with `west build -t menuconfig` (/ key) or grep")
            print("    the Kconfig files; it may not exist in this Zephyr version.")
        elif kind == "dependency":
            want, got, deps = det
            terms = off_terms(deps)
            hw = [t for t in terms if t.startswith(HW_PREFIXES)]
            cfg = [t for t in terms if not t.startswith(HW_PREFIXES)]
            print("CONFIG_%s: wanted %s, got %s; unmet dependency." % (sym, want, got))
            # For a long OR list the last term is usually the generic one (CPU_HAS_FPU, I2C, ...);
            # show it first, then the rest.
            if len(terms) > 6:
                print("    Dependency list has %d terms (most are other vendors' SoCs); last term: %s"
                      % (len(terms), terms[-1]))
            if cfg and not hw:
                print("    Fix: also enable %s in prj.conf." % ", ".join("CONFIG_" + c for c in cfg[:4]))
            elif terms and terms[-1].startswith("DT_HAS_"):
                compat = terms[-1][len("DT_HAS_"):-len("_ENABLED")].lower()
                print("    Needs %s: no enabled devicetree node with a compatible like '%s'."
                      % (terms[-1], compat.replace("_", ",", 1).replace("_", "-")))
                print("    Fix: set status = \"okay\" on that node in boards/<board>.overlay (check")
                print("    build/zephyr/zephyr.dts for the node and its status).")
            elif hw and terms[-1].startswith(HW_PREFIXES):
                print("    Not fixable in prj.conf: needs %s, a property of this board/SoC or its"
                      % terms[-1])
                print("    devicetree. Drop the option, or use a board that has the feature.")
            else:
                print("    Unmet terms: %s" % ", ".join(terms[:8]))
                print("    Enable the CONFIG_ ones; SOC_/CPU_HAS_/DT_HAS_ ones come from the board.")
        else:
            print("other: %s" % det[:300])
    if not found:
        print("kconfig-why: no Kconfig warnings in %s" % log)
    return 1 if found else 0


def show(build, syms):
    path = "%s/zephyr/.config" % build
    try:
        cfg = open(path, encoding="utf-8").read()
    except OSError as e:
        sys.exit("kconfig-why: %s (run west build first)" % e)
    for s in syms:
        s = s if s.startswith("CONFIG_") else "CONFIG_" + s
        m = re.search(r"^%s=(.*)$" % re.escape(s), cfg, re.M)
        if m:
            print("%s=%s" % (s, m.group(1)))
        elif re.search(r"^# %s is not set$" % re.escape(s), cfg, re.M):
            print("%s is not set (n)" % s)
        else:
            print("%s: not in .config (undefined, or its menu's dependency is off)" % s)
    return 0


def main(argv):
    if len(argv) >= 3 and argv[1] == "-d":
        return show(argv[2], argv[3:])
    if len(argv) == 2 and not argv[1].startswith("-"):
        return explain(argv[1])
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
