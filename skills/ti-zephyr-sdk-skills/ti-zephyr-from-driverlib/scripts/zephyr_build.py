# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
"""Read a Zephyr build directory without running code from it.

The devicetree is parsed again from <build>/zephyr/zephyr.dts with edtlib and the bindings the
build used, instead of unpickling zephyr/edt.pickle: unpickling a file from an untrusted build
directory can run arbitrary code. Gives the same nodes as the pickle.
"""
import os
import re
import sys


def cmake_cache(bdir):
    """CMakeCache.txt of a build as {name: value}; {} if missing."""
    out = {}
    try:
        with open(os.path.join(bdir, "CMakeCache.txt"), encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"^([A-Za-z_][\w.-]*):[A-Z]+=(.*)$", line.rstrip("\n"))
                if m:
                    out[m.group(1)] = m.group(2)
    except OSError:
        pass
    return out


def build_board(bdir):
    """Board target the build was configured for (e.g. lp_mspm0g3507/mspm0g3507), or ''."""
    c = cmake_cache(bdir)
    return c.get("CACHED_BOARD") or c.get("BOARD", "")


def same_board(want, built):
    """True if the board target `want` names the build's target `built`.

    `lp_mspm0g3507` matches `lp_mspm0g3507/mspm0g3507` (the default SoC), and a full target must
    match exactly.
    """
    if not built:
        return False
    return want == built or ("/" not in want and built.split("/")[0] == want)


def load_edt(root, bdir):
    """The build's devicetree as an edtlib.EDT, from zephyr.dts and the build's bindings."""
    dts = os.path.join(bdir, "zephyr", "zephyr.dts")
    if not os.path.isfile(dts):
        sys.exit("no %s; build the app first" % dts)
    c = cmake_cache(bdir)
    zbase = c.get("ZEPHYR_BASE") or os.path.join(root, "zephyr")
    bindings = [b for b in c.get("CACHED_DTS_ROOT_BINDINGS", "").split(";") if b]
    if not bindings:
        bindings = [os.path.join(zbase, "dts", "bindings")]
    sys.path.insert(0, os.path.join(zbase, "scripts", "dts", "python-devicetree", "src"))
    from devicetree import edtlib  # noqa: E402  (path set just above)
    return edtlib.EDT(dts, bindings, default_prop_types=True,
                      infer_binding_for_paths=["/zephyr,user", "/cpus"], werror=False)
