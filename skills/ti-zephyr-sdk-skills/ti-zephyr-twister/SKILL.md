---
name: ti-zephyr-twister
description: Run Zephyr's twister test runner for a TI board (MSPM0, MSPM33, AM13, AM62L) - build-only across boards, or on hardware where it flashes the board and checks the console - and read the result from twister.json. A script builds the twister command for one board and pins flashing to one debug probe by serial, which matters with several TI LaunchPads connected because twister does not pass the probe serial for the XDS110; it also adds the TI OpenOCD for a west clone. Use when the user says "run the tests", "run twister", "test on hardware", "which tests failed", "build all samples for my board", or "add a test for my app".
license: BSD-3-Clause
---

# Twister on TI boards

Twister builds every test or sample under the given folders (each needs a `testcase.yaml` or
`sample.yaml`), and in hardware mode flashes each one and matches the console against the
`harness_config` in that YAML.

On hardware it flashes the board: get the user's go-ahead and use `--dry-run` first.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Upstream:
`https://docs.zephyrproject.org/latest/develop/test/twister.html`.

## Prerequisites

- The workspace venv is active; `source scripts/ti-zephyr-env.sh` returns 0.
- Hardware mode: the board is connected, and you know its probe serial (the part after
  `CMSIS-DAP_` in `ls /dev/serial/by-id/`, e.g. `MG350001`). AM62L boots over USB DFU or SD card,
  so hardware mode with this script covers MSPM0, MSPM33 and AM13.

## Steps

1. Build-only (no board needed), any number of boards:
   ```
   west twister -T <dir> -p lp_mspm0g3507 -p lp_mspm0l2228 --build-only -O twister-out
   ```
   Or for one board: `scripts/twister-hw.sh -p <board> -T <dir> --build-only`.
2. On hardware, one board at a time. Dry run, then run:
   ```
   scripts/twister-hw.sh -p lp_mspm0g3507 -T <dir> -s MG350001 --dry-run
   scripts/twister-hw.sh -p lp_mspm0g3507 -T <dir> -s MG350001
   ```
   It adds `--device-testing`, the probe's `-if00` console as `--device-serial` at 115200, and
   `--west-flash=--cmd-pre-init=adapter serial <serial>`. For a west clone it also adds
   `--openocd=<TI build>,--openocd-search=<its scripts>`. Without `-s` it lists the probes and stops.
3. Read the result:
   ```
   scripts/twister-summary.py twister-out
   ```
   Counts per status, then each failing suite with twister's reason and the log to read:
   `build.log` (build errors), `handler.log` / `device.log` (flash and console).
4. Rerun only what failed: `west twister --only-failed -O twister-out ...` (same options).

Where tests live: `ti-zephyr/samples/` and `ti-zephyr/tests/` (TI), `zephyr/samples/` and
`zephyr/tests/` (upstream). An app with a `sample.yaml` or `testcase.yaml` (as `ti-zephyr-new-app` creates,
if installed) works with `-T <app-dir>`.

## Verify

- The run ends with `N of N executed test cases passed`.
- Hardware mode flashed the right board: the flash output in `device.log` or the twister log
  shows `serial number = <your probe>`.
- `scripts/twister-summary.py` exits 0.

## Gotchas

- Several XDS110 probes connected and no probe pinning: twister adds no probe serial for the
  XDS110, so OpenOCD takes the first probe it finds and may flash another board. Always pin it
  (the script does).
- `platform_allow` in a test's YAML skips other boards: `filtered` in the summary is not a failure.
- Hardware run fails with a timeout but flashing worked: wrong `--device-serial` (the `-if03`
  port is silent), or the console is held by another program (close picocom/minicom).
- A test's regex does not match: the board prints something else (for example `Hello World!` in
  SDK 01.00.00.02 vs `Hello TI!` on `next`); check `device.log`.
- AM13/MSPM33 in a west clone fail to flash with the stock OpenOCD: use the script, or pass the
  `--west-flash="--openocd=<ti-openocd>,--openocd-search=<ti-openocd>/../share/openocd/scripts"`.
- `-O` reuses the folder: twister renames an old one to `twister-out.1`; delete old ones when done.
