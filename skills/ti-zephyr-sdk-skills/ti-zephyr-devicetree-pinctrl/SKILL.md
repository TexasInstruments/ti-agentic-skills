---
name: ti-zephyr-devicetree-pinctrl
description: Enable, disable and re-pin peripherals of a TI board (MSPM0, MSPM33, AM13, AM62L) with a devicetree overlay - set status = "okay", choose pins with pinctrl-0, change properties, add aliases and chosen nodes - and check the result in build/zephyr/zephyr.dts. A read-only script lists the pin groups the SoC offers (which are free, in use, or referenced by a disabled node), shows each property of a node with the file and line that set it, and lists node status. Use when the user says "enable I2C1", "which pins can I use for UART", "move SPI to other pins", "my overlay has no effect", "device not ready", "DT_HAS_..._ENABLED", or "add an alias".
license: BSD-3-Clause
---

# Devicetree and pin control for TI boards

The board devicetree (`zephyr/boards/ti/<board>/<board>.dts`) describes the hardware; most
peripherals are present but `status = "disabled"`. An application changes it with an overlay,
never by editing the SDK files.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). TI pages: `board_support/<family>/index`
(board pinout, features) and `components/soc_peripheral_drivers/<peripheral>/index`
(`pinctrl`, `i2c`, `gpio`, ...). Upstream:
`https://docs.zephyrproject.org/latest/build/dts/howtos.html`.

## Names per family

| Family | Peripheral node labels | Pin group labels |
|---|---|---|
| MSPM0 | `uart0`, `i2c1`, `spi0`, `gpioa` | `<periph>_<signal>_<pin>`: `i2c1_scl_pa17`, `uart0_tx_pa10` |
| MSPM33 | `unicomm<N>_uart`, `unicomm<N>_i2c`, `unicomm<N>_spi` | `uc<N>_<signal>_<pin>`: `uc12_tx_pa10` |
| AM13 | `unicomm<N>_uart`, `unicomm<N>_i2c`, `unicomm<N>_spi` | `uc<N>_<signals>_<pin>`: `uc4_tx_sda_pico_pa0` |
| AM62L | `main_uart0` (console), `main_i2c0`, `main_i2c1`, `main_gpio0_3` | board-defined in `am62l_evm_am62l3_a53-pinctrl.dtsi`: `uart0_rx_default` |

On MSPM33 and AM13 the `_uart`, `_i2c` and `_spi` nodes of one `unicomm<N>` share its pins:
enable only one of them.

## Steps

1. Build once (any app) so the lookups have data, then find the node and its pins:
   ```
   scripts/dt-query.py -d <build-dir> status '^i2c'          # nodes and okay/disabled
   scripts/dt-query.py -d <build-dir> node i2c1               # properties, with the file:line that set each
   scripts/dt-query.py -d <build-dir> pins '^i2c1_s(cl|da)_'  # pin groups the SoC offers for it
   ```
   `pins` marks each group `in use by <node>`, `ref'd by <node> (disabled)` (the board's default
   pins for a peripheral that is off), or `free`. The `ref'd by ... (disabled)` ones are the
   LaunchPad's intended pins for that peripheral; prefer them.
2. Write `boards/<board>.overlay` in the app (`/` in the target becomes `_`). Enable with the
   board's default pins:
   ```
   &i2c1 {
   	status = "okay";
   };
   ```
   Move it to other pins (one SCL and one SDA group of the same instance):
   ```
   &i2c1 {
   	status = "okay";
   	pinctrl-0 = <&i2c1_scl_pb2 &i2c1_sda_pb3>;
   	pinctrl-names = "default";
   };
   ```
   Add an alias the app can use: `/ { aliases { my-sensor-bus = &i2c1; }; };`.
3. Enable the subsystem in `prj.conf` too (`CONFIG_I2C=y`, `CONFIG_GPIO=y`, ...): the overlay
   only describes the hardware; Kconfig decides what is compiled (check the value in
   `build/zephyr/.config`; skill `ti-zephyr-kconfig` explains warnings, if installed).
4. Rebuild with `-p always` and check (steps 5-6).
5. In code, get the device with `DEVICE_DT_GET(DT_NODELABEL(i2c1))` (or `DT_ALIAS(...)`) and
   check `device_is_ready()` before use.

## Verify

- `scripts/dt-query.py -d <build-dir> node i2c1` shows `status = "okay"` with your overlay as
  its source (`<- .../boards/<board>.overlay:<line>`), and the `pinctrl-0` you chose.
- The build log has `Found devicetree overlay: .../boards/<board>.overlay`.
- At run time `device_is_ready()` returns true (tested: `lp_mspm0g3507` printed
  `i2c1 i2c@400f2000 ready=1` after enabling `&i2c1`).

## Gotchas

- Overlay has no effect: wrong file name (must match the board target with `/` -> `_`), no
  `-p always` after adding it, or a typo in the label (`&i2c1`, not `&I2C1`). `node` shows which
  file set each property, so a missing overlay is easy to spot.
- `device_is_ready()` false although `status = "okay"`: the driver is not compiled in (missing
  `CONFIG_I2C=y`), or the pins clash with another enabled node (`pins` shows who uses them).
- `undefined node label 'i2c1_scl_pb2'`: that pin cannot carry that signal on this SoC. List the
  valid ones with `pins`.
- Pins used by the console UART (`zephyr,console` in `scripts/dt-query.py -d <build> chosen`)
  are taken: moving another peripheral onto them silences the console.
- A pin group must belong to the same instance as the node: `i2c0_*` groups do not work on `&i2c1`.
