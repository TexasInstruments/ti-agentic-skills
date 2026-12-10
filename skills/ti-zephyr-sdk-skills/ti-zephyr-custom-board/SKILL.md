---
name: ti-zephyr-custom-board
description: Create a Zephyr board definition for the user's own hardware based on a TI MCU (MSPM0, MSPM33, AM13), starting from the matching TI LaunchPad. A script copies the LaunchPad's board files (board.yml, Kconfig, defconfig, devicetree, twister YAML, OpenOCD support) into a board root outside the SDK under a new name, renames every reference, and the skill then walks through adapting the devicetree (console UART, LEDs, buttons, pins, clock, enabled peripherals) and building with BOARD_ROOT. Use when the user says "custom board", "my own PCB", "port Zephyr to my board", "new board", "board bring-up", or "my board uses a different UART / LED pin than the LaunchPad".
license: BSD-3-Clause
---

# Custom board from a TI LaunchPad

A board in Zephyr is a directory of files. The fastest correct start is a copy of the LaunchPad
with the same SoC, renamed, kept outside the SDK so SDK updates do not overwrite it.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Upstream:
`https://docs.zephyrproject.org/latest/hardware/porting/board_porting.html`. TI board pages:
`board_support/<family>/index` in the ti-zephyr docs (LaunchPad pinout, jumpers).

## Prerequisites

- The workspace venv is active; `source scripts/ti-zephyr-env.sh` returns 0.
- The SoC of the custom board and its schematic (console UART pins, LEDs, buttons, crystal).
- A LaunchPad with the same SoC (or the closest part of the family):

  | SoC | Start from |
  |---|---|
  | MSPM0G3507 / G3519 / L2228 | `lp_mspm0g3507` / `lp_mspm0g3519` / `lp_mspm0l2228` |
  | MSPM33C321A | `lp_mspm33c321a` |
  | AM13E230 | `lp_am13e230` |

  Another SoC variant (other package, memory size): start from the closest LaunchPad, then
  change the SoC in `board.yml` (`socs: - name:`) and `Kconfig.<board>` (`select SOC_...`) to a
  SoC listed under `zephyr/soc/ti/`. AM62L boards are not covered.

## Steps

1. Create the board (no SDK file is changed):
   ```
   scripts/new-board.sh -f lp_mspm0g3507 -n my_board -r ~/my-boards [-v <vendor>] [--full-name "My board"]
   ```
   It writes `~/my-boards/boards/<vendor>/my_board/` (vendor default `custom`) and lists the
   files. A `-v` that is a registered devicetree vendor prefix is written to `board.yml`;
   otherwise the vendor line is dropped (it is optional).
2. Build the hello sample unchanged before editing anything. It must build and, on a LaunchPad,
   still run:
   ```
   west build -p always -b my_board <hello-sample> -- -DBOARD_ROOT=$HOME/my-boards
   ```
   Put `list(APPEND BOARD_ROOT $ENV{HOME}/my-boards)` before `find_package(Zephyr)` in the app's
   `CMakeLists.txt` to avoid passing it every time.
3. Edit `my_board.dts` for the hardware, one change at a time, rebuilding after each:

   | Board difference | Where in `my_board.dts` |
   |---|---|
   | Console on another UART | `chosen { zephyr,console = &<uart>; zephyr,shell-uart = &<uart>; }`, set that UART `status = "okay"` with its `pinctrl-0` |
   | LEDs, buttons on other pins | `leds` / `buttons` nodes: `gpios = <&gpio<port> <pin> GPIO_ACTIVE_...>`; keep the `led0`/`sw0` aliases samples use |
   | Peripheral not on the board | `status = "disabled"` on its node |
   | Different pins for a peripheral | `pinctrl-0 = <&...>` with groups from the SoC's pinctrl file (groups named `<periph>_<signal>_p<port><pin>`; list them in `build/zephyr/zephyr.dts.pre`, or with skill `ti-zephyr-devicetree-pinctrl` if installed) |
   | Other crystal or clock | `&hfxt` / `&lfxt` (crystals: enable or disable, frequency), `&syspll` (multipliers), `&sysosc`; read the properties in the LaunchPad `.dts` and the binding |
   | Less flash or RAM (other variant) | `&flash0` and the SRAM node in `chosen { zephyr,sram }` (`&sram0`; AM13 `&sram0_1_2`) `reg`, and `ram`/`flash` in `my_board.yaml` |

   Keep the SoC `.dtsi` includes at the top; they describe the chip, not the board.
4. `my_board_defconfig`: board-wide Kconfig defaults (console, clock control). App options go in
   the app's `prj.conf`, not here.
5. `my_board.yaml`: what twister may test (`ram`, `flash` in KB, `supported:` features). Remove
   features the board does not have, so twister skips their tests.
6. Flash and check the console: `west flash -d build` (in a west clone add `--openocd` and
   `--openocd-search` for the self-built TI OpenOCD), console on the XDS110 `-if00` port at
   115200 (skills `ti-zephyr-flash` and `ti-zephyr-serial-console` if installed). With the same
   XDS110 probe and SoC, `support/openocd.cfg` works unchanged.

## Verify

- `west build -b my_board ... -DBOARD_ROOT=...` prints `Board: my_board` and succeeds.
- The board prints `Hello World! my_board/<soc>` (or `Hello TI!` on `next`).
- `grep -rn <launchpad-name> <board-dir>` finds nothing (all names replaced; `--full-name` text excepted).

## Gotchas

- Samples and tests carry per-board files named after the board (`boards/lp_mspm0g3507.overlay`,
  `.conf`); they do not apply to `my_board`. Copy the ones you need and rename them.
- `platform_allow: lp_mspm0g3507` in a sample's YAML excludes `my_board` from twister; pass
  `--force-platform` or add the board to a copy of the YAML.
- Board names must be unique in the whole tree: the script refuses a name that exists.
- `board.yml` `vendor` must be a registered prefix (`zephyr/dts/bindings/vendor-prefixes.txt`),
  or the build fails; the script handles this, but watch it when editing by hand.
- A wrong console UART gives a silent board, not a build error: change the console last, after
  the copy is proven to run, and check the pins against the schematic.
- Prefer an overlay in the app for one-off changes; a custom board is for hardware that differs
  for every app.
