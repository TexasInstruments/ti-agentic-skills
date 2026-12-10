---
name: ti-zephyr-fault-debug
description: Explain a crash of a Zephyr app on a TI board (MSPM0, MSPM33, AM13) from the console - HARD FAULT, BUS FAULT, USAGE FAULT, MPU FAULT, k_oops, k_panic, ASSERTION FAIL, or "ZEPHYR FATAL ERROR" - by decoding the fault dump against the build's ELF into function and file:line for the faulting pc and its caller, with what the fault type usually means. It recognizes a call through a NULL function pointer, a NULL struct pointer, and a stack overflow on cores without a stack guard (MSPM0 Cortex-M0+). Also covers enabling more fault detail and attaching gdb with west debug. Use when the board prints a fault and stops, when the app "hangs" or reboots after a while, or the user says "hard fault", "bus fault", "crash", "what does this register dump mean", or "debug with gdb".
license: BSD-3-Clause
---

# Fault and crash debugging on TI boards

When Zephyr hits a fault it prints a dump on the console and halts. The dump has the faulting
`pc` and the return address `lr`; the build's `zephyr.elf` turns them into source lines.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Upstream:
`https://docs.zephyrproject.org/latest/develop/debug/index.html` and
`https://docs.zephyrproject.org/latest/kernel/services/other/fatal.html`.

## Prerequisites

- The build directory of the image that crashed, unchanged since it was flashed (same sources,
  same options). A rebuild after editing gives wrong lines.
- The console output with the dump: the XDS110 `-if00` port at 115200 (skill
  `ti-zephyr-serial-console` if installed). Start the capture before the reset so nothing is missed.

## Steps

1. Capture the console until the dump, then decode it:
   ```
   scripts/fault-decode.py -d build console.log
   ```
   (or pipe the pasted text on stdin). It takes the last dump in the log and prints: the fault
   kind and what it usually means, the detail lines (BFAR/MMFAR address, "Stack overflow",
   "Illegal use of the EPSR"), the fatal reason and thread when `CONFIG_LOG` is on, then `pc`
   and `lr` as `function at file:line`, inlined frames included.
2. Read the result with these rules:

   | What the decoder shows | Likely cause | Next step |
   |---|---|---|
   | `pc = 0x00000000`, "a call through a NULL function pointer" | an unset callback or `struct device` API pointer | the `lr` line is the caller: check the pointer there |
   | BUS FAULT with `BFAR` near 0 (< 0x1000) | a NULL struct pointer; BFAR is the field offset | which pointer at the `pc` line is NULL |
   | BUS FAULT with `BFAR` at a peripheral address | the peripheral is off (clock, power, `status = "disabled"`) | set `status = "okay"` on the node in `boards/<board>.overlay` (skill `ti-zephyr-devicetree-pinctrl` if installed) |
   | USAGE FAULT "Stack overflow" (MSPM33, AM13) | the thread at `pc` ran out of stack | raise its stack size |
   | HARD FAULT and the "Hint: ... look like data" line (MSPM0) | stack overflow with no stack guard: registers hold the overwritten buffer | `CONFIG_STACK_SENTINEL=y`, `CONFIG_THREAD_ANALYZER=y`, raise the stack size |
   | ASSERTION FAIL `[cond] @ file:line` | the condition at that line failed | the printed line is the truth; `pc` is inside the assert code |
   | No fault line, just registers | `k_oops()`/`k_panic()` or a kernel check | with `-Os`, `pc` can be the end of the function; the call before it is the cause |

3. Not enough detail? Rebuild with more and reproduce:
   ```
   CONFIG_LOG=y                # "ZEPHYR FATAL ERROR n: <reason>" and the thread name
   CONFIG_THREAD_NAME=y
   CONFIG_ASSERT=y             # catch bad arguments earlier, with file:line
   CONFIG_STACK_SENTINEL=y     # MSPM0: detects stack overflow at the next context switch
   CONFIG_THREAD_ANALYZER=y    # per-thread stack use printed at run time
   CONFIG_DEBUG_OPTIMIZATIONS=y  # -Og: lines match the source, bigger image
   ```
4. Step through with gdb (interactive, the user's terminal). The board must be the only one
   flashed, so pin the probe:
   ```
   west debug -d build --cmd-pre-init "adapter serial <probe-serial>"
   ```
   In gdb: `break z_arm_fatal_error`, `continue`, then `bt` and `p *esf` when it stops. For a
   west clone add `--openocd <ti-openocd> --openocd-search <ti-openocd>/../share/openocd/scripts`
   (the self-built TI OpenOCD; skill `ti-zephyr-flash` if installed). `west debug`
   flashes first; `west attach` does not, but connecting may reset the board, so break before the
   crash instead of attaching after it.

## What each family reports

| Family | Core | Fault detail | Stack overflow |
|---|---|---|---|
| MSPM0 | Cortex-M0+ | every fault is HARD FAULT; no BFAR/MMFAR | no hardware guard: corrupt registers, odd HARD FAULT, or a hang |
| MSPM33, AM13 | Cortex-M33 | BUS / USAGE / MPU FAULT with the detail line and address | stack limit guard (`CONFIG_HW_STACK_PROTECTION`): "Stack overflow (context area not valid)" |
| AM62L | Cortex-A53 | arm64 dump (ELR, ESR, FAR); the decoder reads only `pc`/`lr` of Cortex-M | MMU guard |

## Verify

- `fault-decode.py` exits 0 and names a function in the user's code (or the kernel function and,
  in `lr`, the user's caller).
- After the fix, the same test runs past the old crash point on the board.

## Gotchas

- Wrong lines: the ELF is not the image that ran (rebuilt, or another board's build). Rebuild
  without changes and reflash, then reproduce.
- An `lr` of `0xfffffff9`/`0xfffffffd` is an exception-return value, not code: the fault came
  right after an interrupt or context switch; use `pc`.
- Interrupts: a fault in an ISR prints "Fault during interrupt handling"; the `pc` is in the ISR.
- No dump at all, board silent: the console UART itself may be broken, or the stack overflowed
  into the kernel. Try `west debug` and `bt`, or `CONFIG_STACK_SENTINEL=y` on MSPM0.
- Reboot loops instead of a halt: the app or a watchdog resets the board after the fault; capture
  with a longer `-t` to catch the dump before the next boot banner.
