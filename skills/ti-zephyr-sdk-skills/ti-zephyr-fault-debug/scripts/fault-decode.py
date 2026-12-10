#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Decode a Zephyr fault or assert dump from a TI board's console into source lines. Reads only.

  fault-decode.py -d <build-dir> [console.log]      (reads stdin without a file)

Finds the last fault in the log (Cortex-M HARD/BUS/USAGE/MPU/SECURE FAULT, k_oops, k_panic,
ASSERTION FAIL), strips timestamps and colours added by CONFIG_LOG, and prints:
  - what kind of fault it is and what it usually means, from the lines Zephyr printed
    (fault type, BFAR/MMFAR address, fatal reason, thread);
  - the faulting pc and the caller (lr) as function and file:line, with addr2line on the build's
    zephyr.elf (inlined frames too);
  - hints: pc 0 (call through a NULL function pointer, look at lr), a bad address near 0 (NULL
    struct pointer), register values that look like overwritten stack data (stack overflow on a
    core with no stack guard, like the MSPM0 Cortex-M0+).
The build must be the one that was flashed: a rebuilt ELF gives wrong lines.
"""
import argparse
import os
import re
import subprocess
import sys

ANSI = re.compile(r"\x1b\[[0-9;]*m")
# CONFIG_LOG prefix "[00:00:00.100,000] <err> os: "; keep the indent of detail lines after it
LOGPFX = re.compile(r"^\[[0-9:.,]+\] ?(<\w+> \w+: )?")

KINDS = [
    ("***** HARD FAULT *****", "hard fault", "a fault the core could not handle more precisely. On "
     "Cortex-M0+ (MSPM0) every fault is a hard fault: bad address, NULL call, stack overflow."),
    ("***** BUS FAULT *****", "bus fault", "a load or store to an address with no memory or "
     "peripheral behind it, or a peripheral whose clock or power is off."),
    ("***** MPU FAULT *****", "MPU fault", "an access the MPU forbids: write to flash or a "
     "read-only region, execute from RAM, or a thread stack guard hit."),
    ("***** USAGE FAULT *****", "usage fault", "an illegal instruction state: divide by zero, "
     "unaligned access, undefined instruction, jump to an even address or 0 (NULL function "
     "pointer), or a stack overflow caught by the stack limit."),
    ("***** SECURE FAULT *****", "secure fault", "a TrustZone violation between secure and "
     "non-secure code."),
    ("ASSERTION FAIL", "assertion", "an __ASSERT() in the code failed; the line names the file "
     "and condition. Fix the caller, do not disable asserts."),
]
DETAILS = {
    "Precise data bus error": "the BFAR address below is the exact address that was accessed.",
    "Imprecise data bus error": "a buffered write failed; pc is a few instructions after the "
                                "store. Look at the stores just before pc.",
    "Instruction bus error": "code was fetched from an invalid address (corrupted function "
                             "pointer or return address).",
    "Data Access Violation": "the MMFAR address below is the address that was accessed.",
    "Instruction Access Violation": "code was fetched from memory that must not be executed.",
    "Division by zero": "integer divide by zero (CONFIG_ARM_..._DIV_0 traps are on).",
    "Unaligned memory access": "a multi-byte access to an unaligned address, often a cast of "
                               "a byte buffer to a struct or uint32_t pointer.",
    "Stack overflow (context area not valid)": "a thread used more stack than it has: raise "
                                               "its stack size (K_THREAD_STACK_DEFINE, "
                                               "CONFIG_MAIN_STACK_SIZE, CONFIG_ISR_STACK_SIZE).",
    "Illegal use of the EPSR": "a jump to an address with bit 0 clear, usually a NULL or "
                               "corrupted function pointer (pc 0).",
    "Attempt to execute undefined instruction": "code jumped into data, or the image does not "
                                                "match the CPU.",
    "Stacking error": "the core could not push the exception frame: the stack pointer is out "
                      "of its stack (overflow).",
    "Fault escalation (see below)": "a configurable fault was escalated; the lines below name it.",
}
REASONS = {"0": "CPU exception", "1": "spurious interrupt (an enabled IRQ with no handler)",
           "2": "stack check failed (CONFIG_STACK_SENTINEL or canaries: stack overflow)",
           "3": "kernel oops (k_oops(), or a fatal error in a thread)",
           "4": "kernel panic (k_panic())"}


def clean(text):
    out = []
    for line in text.replace("\r", "").splitlines():
        line = LOGPFX.sub("", ANSI.sub("", line)).rstrip()
        out.append(line)
    return out


def last_fault(lines):
    """Lines of the last fault: from its first marker to the halt (or the end of the log)."""
    starts = [i for i, l in enumerate(lines)
              if any(k[0] in l for k in KINDS) or l.startswith("r0/a1:")]
    if not starts:
        return []
    s = starts[-1]
    # walk back over the marker lines that belong to this dump (type, details, assert text)
    while s > 0 and (any(k[0] in lines[s - 1] for k in KINDS) or lines[s - 1].startswith(("  ", "\t"))):
        s -= 1
    end = len(lines)
    for j in range(s, len(lines)):
        if "Halting system" in lines[j] or lines[j].startswith("*** Booting Zephyr"):
            end = j + 1 if "Halting" in lines[j] else j
            break
    return lines[s:end]


def regs(dump):
    r = {}
    for l in dump:
        m = re.search(r"Faulting instruction address \(r15/pc\):\s*(0x[0-9a-f]+)", l)
        if m:
            r["pc"] = int(m.group(1), 16)
        for name, val in re.findall(r"(r0/a1|r1/a2|r2/a3|r3/a4|r12/ip|r14/lr):\s+(0x[0-9a-f]+)", l):
            r[name] = int(val, 16)
    return r


def toolchain_addr2line(bdir):
    try:
        cache = open(os.path.join(bdir, "CMakeCache.txt"), encoding="utf-8").read()
    except OSError:
        sys.exit("fault-decode: %s is not a build directory (no CMakeCache.txt)" % bdir)
    m = re.search(r"^CMAKE_ADDR2LINE:FILEPATH=(.+)$", cache, re.M)
    if m and os.path.isfile(m.group(1)):
        return m.group(1)
    m = re.search(r"^CMAKE_OBJDUMP:FILEPATH=(.+)objdump$", cache, re.M)
    if m and os.path.isfile(m.group(1) + "addr2line"):
        return m.group(1) + "addr2line"
    return "addr2line"


def where(a2l, elf, addr, root):
    r = subprocess.run([a2l, "-e", elf, "-f", "-i", "-p", "-C", hex(addr)], capture_output=True, text=True)
    out = []
    for line in r.stdout.strip().splitlines():
        for p in sorted(root, key=len, reverse=True):
            if p:
                line = line.replace(p.rstrip("/") + "/", "")
        out.append(line.strip())
    return out or ["?? (address not in the ELF)"]


def looks_like_stack_data(v):
    """Four consecutive byte values (0x83828180, 0x6f6e6d6c) or the same byte (0xaaaaaaaa,
    the stack fill pattern) suggest the registers were loaded from overwritten stack."""
    b = [(v >> s) & 0xff for s in (0, 8, 16, 24)]
    return v not in (0, 0xffffffff) and (all(b[i + 1] == b[i] + 1 for i in range(3)) or
                                         (len(set(b)) == 1 and b[0] in (0xaa, 0x55)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-d", "--build-dir", default="build")
    ap.add_argument("log", nargs="?")
    a = ap.parse_args()
    text = open(a.log, encoding="utf-8", errors="replace").read() if a.log else sys.stdin.read()
    lines = clean(text)
    dump = last_fault(lines)
    if not dump:
        print("fault-decode: no fault, oops or assert dump found in the log.")
        print("  Is CONFIG_EXCEPTION_DEBUG on (default y)? Did the capture start before the reset?")
        return 1
    elf = os.path.join(a.build_dir, "zephyr", "zephyr.elf")
    if not os.path.isfile(elf):
        sys.exit("fault-decode: no %s" % elf)
    a2l = toolchain_addr2line(a.build_dir)
    root = [os.environ.get("ZEPHYR_BASE", ""), os.path.dirname(os.environ.get("ZEPHYR_BASE", "")),
            os.getcwd()]
    cache = open(os.path.join(a.build_dir, "CMakeCache.txt"), encoding="utf-8").read()
    m = re.search(r"^APPLICATION_SOURCE_DIR:PATH=(.+)$", cache, re.M)
    if m:
        root.append(m.group(1))

    print("Fault dump (%d lines):" % len(dump))
    for l in dump:
        print("  | " + l)
    print()
    kind = next((k for k in KINDS if any(k[0] in l for l in dump)), None)
    if kind:
        print("Kind: %s - %s" % (kind[1], kind[2]))
    elif any(l.startswith("r0/a1:") for l in dump):
        print("Kind: fatal error without a fault line - usually k_oops()/k_panic() or a kernel "
              "check; the reason line (with CONFIG_LOG) says which.")
    for l in dump:
        s = l.strip()
        if s in DETAILS:
            print("  %s: %s" % (s, DETAILS[s]))
        m = re.search(r"(BFAR|MMFAR) Address:\s*(0x[0-9a-f]+)", s)
        if m:
            addr = int(m.group(2), 16)
            note = " - near 0: a NULL pointer to a struct (field offset %d)" % addr if addr < 0x1000 else ""
            print("  Accessed address %s%s" % (m.group(2), note))
        m = re.search(r"ZEPHYR FATAL ERROR (\d+): ", s)
        if m:
            print("  Fatal reason %s: %s" % (m.group(1), REASONS.get(m.group(1), "architecture-specific")))
        m = re.search(r"Current thread: (\S+) \((.*)\)", s)
        if m:
            print("  Thread: %s (%s)" % (m.group(2), m.group(1)))
        if s.startswith("ASSERTION FAIL"):
            print("  " + s)
    r = regs(dump)
    pc, lr = r.get("pc"), r.get("r14/lr")
    print()
    if pc is not None:
        if pc < 0x200:
            print("pc = %#010x: execution jumped to address %#x, which is not code - a call "
                  "through a NULL (or nearly NULL) function pointer. The caller is lr:" % (pc, pc))
        else:
            print("pc = %#010x (the instruction that faulted):" % pc)
            for w in where(a2l, elf, pc, root):
                print("    " + w)
    if lr is not None and lr not in (0xffffffff,) and lr < 0xf0000000:
        print("lr = %#010x (return address: the caller, or the function that was running):" % lr)
        for w in where(a2l, elf, lr & ~1, root):
            print("    " + w)
    elif lr is not None:
        print("lr = %#010x: an EXC_RETURN value, the fault happened right after an interrupt or "
              "context switch; use pc." % lr)
    suspicious = [n for n, v in r.items() if n not in ("pc", "xpsr", "r14/lr") and looks_like_stack_data(v)]
    if suspicious:
        print("\nHint: %s hold%s values that look like data, not addresses or counters "
              "(byte sequences or the stack fill pattern). The stack was likely overwritten: a "
              "stack overflow or a buffer overrun on the stack. On MSPM0 (no stack guard) this is "
              "how a stack overflow shows; build with CONFIG_STACK_SENTINEL=y or "
              "CONFIG_THREAD_ANALYZER=y and raise the stack size."
              % (", ".join(suspicious), "s" if len(suspicious) == 1 else ""))
    print("\nCheck that %s is the image that ran: rebuilt or edited sources give wrong lines." % elf)
    return 0


if __name__ == "__main__":
    sys.exit(main())
