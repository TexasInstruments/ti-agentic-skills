---
name: ti-zephyr-footprint
description: Find what uses flash and RAM in a Zephyr build for a TI board (MSPM0, MSPM33, AM13, AM62L) and make it smaller. One script summarizes the build (memory regions, largest modules and symbols from rom_report/ram_report) and, when the link failed with "region FLASH overflowed" or "region RAM overflowed", names the largest sections from the linker map. A second script measures, by rebuilding in a scratch directory, how many bytes each Kconfig change really saves on this app and board, instead of quoting typical numbers. Use when the user says "region FLASH overflowed", "will not fit in region", "my app is too big", "how much RAM is free", "what uses the flash", "reduce code size", or "does LTO help".
license: BSD-3-Clause
---

# Code and RAM footprint on TI boards

The small parts have little memory: `lp_mspm0g3507` has 128 KB flash and 32 KB RAM, `lp_mspm0l2228`
less. Measure first, then change what is large. Every saving is measured on the user's app.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Upstream:
`https://docs.zephyrproject.org/latest/develop/optimizations/footprint.html` and
`https://docs.zephyrproject.org/latest/develop/optimizations/tools.html` (rom_report, ram_report,
puncover).

## Prerequisites

- The workspace venv is active (`west` works). Builds use the user's app and board.
- Real memory sizes of the board: the build's "Memory region" table, or
  `.claude/ti-zephyr-facts/<board>.md` section Memories (skill `ti-zephyr-board-facts` if installed).

## Steps

1. Build, then summarize:
   ```
   west build -b <board> <app> -d build
   scripts/fp-summary.py -d build
   ```
   It prints each memory region (used / size), then for ROM and RAM the largest modules
   (`ZEPHYR_BASE/drivers/i2c`, `kernel/init.c`, the app) and the largest symbols. `--json` for
   scripts, `-n 20` for more lines.
2. Link failed with ``region `FLASH' overflowed by N bytes`` or `` `RAM' ``: run the same command.
   With no `zephyr.elf` it reads `zephyr/zephyr_pre0.map` and lists the largest sections, tagged
   ROM or RAM. A large `.rodata.<name>` or `.bss.<name>` from the app is usually the cause; the
   overflow size is in the build output.
3. Measure candidate changes (takes one build per candidate, about 10 s each on an MCU):
   ```
   scripts/fp-try.sh -b <board> -a <app>
   scripts/fp-try.sh -b <board> -a <app> CONFIG_CBPRINTF_NANO=y "CONFIG_LTO=y,CONFIG_ISR_TABLES_LOCAL_DECLARATION=y"
   ```
   Without arguments it tries a default list and skips options that are already set or not
   built in. Options joined by `,` are one change. Output: FLASH and RAM per candidate and the
   change against the baseline (negative = saved). The app's files are not changed.
4. Put the changes the user accepts in `prj.conf`, rebuild, and run the app (or its twister test)
   on the board: a smaller build that no longer works is not a saving.

## What to try, and what it costs

| Change | Typical effect | Cost |
|---|---|---|
| `CONFIG_CBPRINTF_NANO=y` | flash: smaller printf (784 B on the G3507 test app) | no `%f`, fewer formats |
| `CONFIG_LTO=y` + `CONFIG_ISR_TABLES_LOCAL_DECLARATION=y` | flash (788 B there) | longer link; harder to debug |
| `CONFIG_TIMESLICING=n` | flash and a little RAM (440 B / 40 B) | equal-priority threads no longer share time |
| `CONFIG_BOOT_BANNER=n` | flash (64 B) | no `*** Booting Zephyr` line: twister and the console skill look for it |
| `CONFIG_ASSERT=n`, `CONFIG_LOG=n`, `CONFIG_SHELL=n` | often the largest, when enabled | lose checks, logs, shell |
| Smaller stacks: `CONFIG_MAIN_STACK_SIZE`, `CONFIG_ISR_STACK_SIZE`, `CONFIG_IDLE_STACK_SIZE` | RAM (`z_interrupt_stacks`, `z_main_stack` lead the RAM list) | stack overflow if too small: measure with `CONFIG_THREAD_ANALYZER=y` first |
| `CONFIG_HEAP_MEM_POOL_SIZE` | RAM | `k_malloc` fails if too small |
| Disable unused peripherals in the overlay (`status = "disabled"`) | flash: their drivers are dropped | the peripheral is gone |

The numbers are from one app: measure with `fp-try.sh`; do not promise them. Some options save
nothing on a given app (`CONFIG_PICOLIBC_IO_LONG_LONG=n` and `CONFIG_EARLY_CONSOLE=n` saved 0 B
on the G3507 test app).

## Verify

- `fp-summary.py` exits 0 and its FLASH and RAM numbers match the build's "Memory region" table
  within a few bytes.
- After a change, the app still runs on the board: `west flash` and the console output (skills
  `ti-zephyr-flash`, `ti-zephyr-serial-console` or `ti-zephyr-twister` if installed).

## Gotchas

- "Used" includes stacks and `.noinit` buffers reserved at build time; free RAM at run time is
  what remains after the heap and stacks, not the region's leftover alone.
- `(hidden)` and `(no paths)` in the reports are compiler-generated or toolchain library code
  (libgcc, libc): reduce them through options (printf, long long math), not by editing code.
- AM13 lists the same SRAM twice (`RAM` and `SRAM012`); the summary shows the second as "within
  RAM" so it is not counted twice.
- AM62L runs from DDR; footprint rarely matters there, and the board YAML RAM value is the twister
  filter, not the size.
- Kconfig rejects a candidate (undefined or unmet dependency): `fp-try.sh` reports "build failed"
  and the log path; the Kconfig warning in that log names the option and its unmet dependency
  (skill `ti-zephyr-kconfig` explains it, if installed).
