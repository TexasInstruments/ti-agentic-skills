---
name: ti-zephyr-serial-console
description: Find and open the Zephyr console of a TI board (MSPM0, MSPM33, AM13 LaunchPads over the XDS110 virtual COM port; AM62L EVM Main UART 0), capture the boot output to a log, and check for the `*** Booting Zephyr OS build ***` banner. Use when the user says "no output on the console", "which serial port", "check the board booted", "capture the UART log", or after flashing to verify the application runs.
license: BSD-3-Clause
---

# TI board serial console

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Pages:
`getting_started/<family>/board_setup` (cables, AM62L UART) and
`getting_started/<family>/flash_hello_world` or `flash_hello_ti` (expected output, the name
depends on the version).

## Which port

| Family | Console | Port on Linux |
|---|---|---|
| MSPM0, MSPM33, AM13 | XDS110 back-channel UART on the debug USB cable | `/dev/serial/by-id/usb-Texas_Instruments_XDS110_..._<serial>-if00` (a `/dev/ttyACM*`) |
| AM62L | Main UART 0 on the USB-UART connector | `/dev/ttyUSB0` usually (first of the EVM's FTDI ports) |

Settings: 115200 baud, 8 data bits, no parity, 1 stop bit, no flow control.

The XDS110 shows two ports: `-if00` is the application console, `-if03` is the auxiliary
port and stays silent for these samples. Prefer the `/dev/serial/by-id/` link over
`/dev/ttyACM0`: the number changes with plug order, the link does not.

## Steps

1. List the candidates:
   ```
   scripts/capture.sh --list
   ```
2. Interactive terminal (the user types at the Zephyr shell, if the app has one):
   `picocom -b 115200 <port>` (exit with Ctrl-A Ctrl-X), or `minicom -D <port> -b 115200`.
3. Capture the boot output for a check: start the capture first, then flash or reset, then
   wait for it:
   ```
   scripts/capture.sh -p <port> -t 20 -w 'Booting Zephyr' -o boot.log &
   <flash (west flash, or skill ti-zephyr-flash if installed), or reset the board>
   wait
   ```
   Without the flash skill, a LaunchPad can be reset by pressing its reset button.

## Verify

- `capture.sh -w 'Booting Zephyr'` exits 0 and prints `--- found: Booting Zephyr`.
- The TI hello sample prints, from SDK 01.00.00.02 (`samples/hello_world`):
  ```
  *** Booting Zephyr OS build 64f9c26cca87 ***
  Hello World! lp_mspm33c321a/mspm33c321a
  ```
  and from `next` (`samples/hello_ti`), for example in a west clone:
  ```
  *** Booting Zephyr OS build v4.4.0-ti-01.00.00.02-109-g1b1873060610 ***
  Hello TI! lp_am13e230/am13e23019
  ```
  The board part is the full target with the SoC qualifier. The build string is the
  `git describe` of the zephyr tree when it has git history (a clone), and a bare commit hash
  in an installed SDK; do not treat either as an error.

## Gotchas

- Output missing after a good flash: the listener started after the board had already booted.
  Start the capture first, then flash or reset.
- `Permission denied` on the port: add the user to `dialout` (`sudo usermod -aG dialout $USER`,
  ask first) and log in again.
- `Device or resource busy`: another terminal (picocom, minicom, screen, a twister run) holds the
  port. Close it; `fuser <port>` shows the process.
- Garbled characters: wrong baud rate; all four families use 115200 by default.
- Banner shown twice: the board booted after the flash and again after a reset.
- Two LaunchPads connected: each has its own `/dev/serial/by-id/...<serial>-if00`; match the
  serial with the one used for flashing.
