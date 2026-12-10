---
name: ti-zephyr-flash
description: Flash or boot a built Zephyr application on a TI board - MSPM0, MSPM33 and AM13 LaunchPads with `west flash` over the on-board XDS110 (OpenOCD), and the AM62L EVM over USB DFU, SD card direct boot or U-Boot. Picks the right OpenOCD (bundled in the SDK installer; self-built TexasInstruments/ti-openocd for a GitHub workspace), selects one probe when several boards are connected, and has a dry run. Use when the user says "flash the board", "west flash fails", "Could not find MEM-AP", "no device found", "flash AM13", or "boot Zephyr on AM62L".
license: BSD-3-Clause
---

# Flash a TI board

This skill writes to the board (flash memory, or RAM over USB DFU for AM62L) and, for AM62L SD
boot, to a removable disk. Show the command with `--dry-run` and get the user's go-ahead before
the real run.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Page:
`getting_started/<family>/flash_hello_world` (SDK 01.00.00.02) or `flash_hello_ti` (`next`);
AM62L also `getting_started/am62l/board_setup`.

## Prerequisites

- A finished build (`west build`, skill `ti-zephyr-build` if installed): `<build-dir>/zephyr/zephyr.elf` exists.
- The workspace venv is active; `source scripts/ti-zephyr-env.sh` returns 0.
- The board is connected over USB. LaunchPads: one cable to the XDS110 debug USB port gives both
  the debug probe and the console UART.

## Which OpenOCD

| Workspace (`$TI_ZEPHYR_TYPE`) | AM13, MSPM33, MSPM0 |
|---|---|
| `installer` | bundled TI OpenOCD in `<sdk>/toolchain`; plain `west flash` works |
| `clone` | build `TexasInstruments/ti-openocd` branch `ti-zephyr` ([references/build-ti-openocd.md](references/build-ti-openocd.md)) and pass `--openocd` / `--openocd-search` |

For a clone, the stock OpenOCD of the Zephyr SDK toolchain is picked by default even after the
TI one is installed on `PATH`; it cannot flash AM13 or MSPM33. `scripts/flash.sh` adds the
flags for a clone.

## Steps (MSPM0, MSPM33, AM13)

1. Dry run; it prints the board, the runner, the OpenOCD and the exact west command:
   ```
   scripts/flash.sh -d build --dry-run
   ```
   For a cloned workspace, check the OpenOCD line is the TI build, not `.../zephyr-sdk-*/hosttools/...`.
2. Several boards connected: find the probe serial and pass it with `-s`:
   ```
   ls -l /dev/serial/by-id/
   ```
   The serial is the part after `CMSIS-DAP_` in the link name, without the `-if00`/`-if03`
   suffix: `usb-Texas_Instruments_XDS110__03.00.00.41__Embed_with_CMSIS-DAP_B3DB-ALC-if00` has
   serial `B3DB-ALC`. `flash.sh -s <serial>` turns it into
   `--cmd-pre-init "adapter serial <serial>"`.
3. Start the console listener first if the user wants the boot banner (the XDS110 `-if00` port
   at 115200; skill `ti-zephyr-serial-console` if installed), then flash:
   ```
   scripts/flash.sh -d build
   ```
   Equivalent without the script: installer `west flash -d build`; clone
   `west flash -d build --openocd <ti-openocd> --openocd-search <ti-openocd>/../share/openocd/scripts`.

## Steps (AM62L)

`west flash` uses the `ti_k3_dfu` runner (USB DFU, image in RAM only). For a boot that survives
a power cycle use the SD card. All three methods, with switch settings and the confirmation for
SD card writes: [references/am62l-boot.md](references/am62l-boot.md).

## Verify

- OpenOCD boards: west prints `wrote <n> bytes from file .../zephyr.hex` and ends with
  `shutdown command invoked`, without `Error:` lines. (`Warn : Adding extra erase range` is
  normal: the sector is padded.)
- AM62L DFU: `flashing stage 1` and `flashing stage 2` both finish.
- The console prints `*** Booting Zephyr OS build ... ***` and then, for the TI hello sample,
  `Hello World! <board>/<soc>` (SDK 01.00.00.02) or `Hello TI! <board>/<soc>` (`next`), for
  example `Hello World! lp_mspm33c321a/mspm33c321a`. 115200 8N1.

## Gotchas

- `Error: Could not find MEM-AP to control the core` or `target not examined` on AM13/MSPM33:
  the stock Zephyr SDK OpenOCD is in use (cloned workspace). Use the TI build, see above.
- `unable to find a matching CMSIS-DAP device` / `No device found`: cable in a charge-only port
  or a missing udev rule. Check `lsusb | grep -i 0451`; give the user access to the device
  (TI udev rules or the `plugdev` group) and replug.
- Several boards and no `-s`: OpenOCD takes the first probe, which may be the wrong board.
- Nothing on the console after a good flash: the listener was started after the reset, or the
  wrong `/dev/ttyACM*`/`ttyUSB*` is open. Use the `/dev/serial/by-id/...-if00` link of the probe.
- After flashing, the board boots twice if it is reset again (flash + reset): the banner can
  appear twice.
- `west flash` rebuilds first if sources changed; a build error stops the flash.
