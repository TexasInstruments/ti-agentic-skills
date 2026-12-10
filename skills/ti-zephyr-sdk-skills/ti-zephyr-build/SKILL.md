---
name: ti-zephyr-build
description: Build a Zephyr application for a TI board (MSPM0, MSPM33, AM13, AM62L) with `west build` from the TI Zephyr SDK or a ti-zephyr west workspace - board target names, pristine builds, extra Kconfig fragments and devicetree overlays, sysbuild, where the outputs land (zephyr.elf/hex/bin; AM62L tiboot3.bin and tispl.bin), and how to find the first real error in a failed build. Use when the user says "build hello world", "build hello_ti", "west build fails", "build for lp_mspm0g3507", "add an overlay", or "where is the binary".
license: BSD-3-Clause
---

# Build a Zephyr application for a TI board

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Page:
`getting_started/<family>/build_hello_world` (SDK 01.00.00.02) or `build_hello_ti` (`next`);
upstream reference for options:
`https://docs.zephyrproject.org/latest/develop/west/build-flash-debug.html`.

## Prerequisites

- A ready workspace. If `ti-zephyr-sdk-setup` is installed, run its `check-workspace.sh` first;
  otherwise ask the user to activate the SDK venv (`source <workspace>/.venv/bin/activate`).
- The venv is active in this shell: `echo "$VIRTUAL_ENV"` is the workspace `.venv`
  (installer) or the user's venv (clone). Load the workspace facts with
  `source scripts/ti-zephyr-env.sh`.

## Board targets

| Family | Target | Notes |
|---|---|---|
| MSPM0 | `lp_mspm0g3507`, `lp_mspm0g3519`, `lp_mspm0l2228` | |
| MSPM33 | `lp_mspm33c321a` | |
| AM13 | `lp_am13e230` | |
| AM62L | `am62l_evm/am62l3/a53` | needs `west blobs fetch hal_ti` once (TF-A and firmware blobs) |

The SDK of one family only has the boards of that family; check `$TI_ZEPHYR_FAMILY` matches.

## Steps

1. Go to the TI tree and build the TI hello sample (pristine, so a board change never reuses
   old state). Its name depends on the version: `samples/hello_world` in SDK 01.00.00.02,
   `samples/hello_ti` on `next`; pick the one that exists:
   ```
   cd "$TI_ZEPHYR_ROOT/ti-zephyr"
   app=samples/hello_ti; [ -d "$app" ] || app=samples/hello_world
   west build -p always -b <target> "$app"
   ```
   AM62L, once per workspace before the first build: `west blobs fetch hal_ti`.
2. Any other application: `west build -p always -b <target> <app-dir> [-d <build-dir>]`.
   Upstream samples live in `$TI_ZEPHYR_ROOT/zephyr/samples/` (for example
   `zephyr/samples/basic/blinky`). An application outside the workspace builds the same way, as
   long as the venv is active (`ZEPHYR_BASE` is set by it).
3. Extra configuration without editing the app:
   - Kconfig fragment: `west build ... -- -DEXTRA_CONF_FILE=debug.conf`
   - Devicetree overlay: `west build ... -- -DEXTRA_DTC_OVERLAY_FILE=my.overlay`
   - One option: `west build ... -- -DCONFIG_LOG=y`
   An app picks up `boards/<board>.overlay` and `boards/<board>.conf` by itself; the board part
   is the target with `/` replaced by `_` (`am62l_evm_am62l3_a53.overlay`).
4. Rebuild after code changes: `west build -d <build-dir>` (no `-p`, incremental).

## Outputs

In `<build-dir>/zephyr/` (default `build/zephyr/`):

| File | Use |
|---|---|
| `zephyr.elf` | debug symbols; what OpenOCD flashes on MSPM0/MSPM33/AM13 |
| `zephyr.hex`, `zephyr.bin` | raw images |
| `zephyr.map`, `.config`, `zephyr.dts` | memory map, final Kconfig, final devicetree |
| AM62L: `tiboot3.bin`, `tispl.bin` | SD card boot images (direct boot) |
| AM62L: `zephyr.bin` | for U-Boot `fatload ... go 0x82000000` |

`ninja -C <build-dir> rom_report` / `ram_report` print the footprint per symbol.

## Verify

- Build ends with the memory usage table and `Generating files from .../zephyr.elf for board: <board>`.
- `ls <build-dir>/zephyr/zephyr.elf` exists (AM62L: also `tiboot3.bin` and `tispl.bin`).
- The option or node you set is in the result: `grep CONFIG_X <build-dir>/zephyr/.config`,
  `grep -n <node> <build-dir>/zephyr/zephyr.dts`.

## Finding the real error

Zephyr builds print a lot; the cause is usually the first error, not the last line.

1. Search the output for the first `error:`, `CMake Error`, `devicetree error` or
   `warning: ... was assigned the value ... but got the value` (a Kconfig option that did not stick).
2. Kconfig warnings mean a dependency is missing: the option's `depends on` is shown with
   `west build -t menuconfig` (search with `/`).
3. `devicetree error: ... undefined node label` means the overlay refers to a node the board
   does not have: check names in `<build-dir>/zephyr/zephyr.dts` of a good build.

## Gotchas

- `source directory samples/hello_ti does not exist`: an SDK release before the rename; the
  sample is `samples/hello_world` there.
- `Board qualifiers ... not found` or `No board named`: wrong target spelling, or the SDK of
  another family. List boards with `west boards | grep -E 'mspm|am13|am62l'`.
- `No module named 'elftools'` in `gen_kobject_list.py`: the venv is not active.
- `Could NOT find Zephyr-sdk`: `ZEPHYR_SDK_INSTALL_DIR` unset (installer: activate `.venv`;
  clone: `west sdk install` and `west zephyr-export`).
- Changing the board, overlays or `prj.conf` with an existing build dir: use `-p always`.
- AM62L link errors about missing TF-A or `tiboot3.bin` not produced: run `west blobs fetch hal_ti`.
