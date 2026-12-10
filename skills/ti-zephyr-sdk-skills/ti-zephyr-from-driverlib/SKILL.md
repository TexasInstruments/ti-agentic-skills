---
name: ti-zephyr-from-driverlib
description: Move a bare-metal MSPM0 or MSPM33 project that uses MSP DriverLib and SysConfig (a .syscfg file, ti_msp_dl_config.c/h, DL_* calls) to Zephyr. A script reads the .syscfg and writes the devicetree overlay for its UART, I2C and SPI instances (MSPM0 UART0/I2C1, MSPM33 unicomm UC1_0/UC12) with the real Zephyr pin groups, baud rate and I2C speed, lists the GPIO pins as gpios properties and the Kconfig lines, and names the Zephyr API for every module it does not convert (timers, ADC, DMA, ...). A reference maps the common DL_* calls, IRQ handlers, delay_cycles and the super-loop to Zephyr. Use when the user says "port my driverlib project to Zephyr", "convert my SysConfig", "I have a .syscfg", "what is the Zephyr equivalent of DL_GPIO_setPins", or "migrate from the MSPM0 SDK".
license: BSD-3-Clause
---

# From MSP DriverLib and SysConfig to Zephyr

The hardware choices in a `.syscfg` file (which peripheral instance, which pins, baud rate) map
to a Zephyr devicetree overlay; the `DL_*` code maps to the Zephyr driver API. Convert the
configuration with the script, then rewrite the code with
[references/dl-to-zephyr.md](references/dl-to-zephyr.md).

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Upstream:
`https://docs.zephyrproject.org/latest/build/dts/howtos.html` (overlays) and the driver API pages
`https://docs.zephyrproject.org/latest/hardware/peripherals/index.html`.

## Prerequisites

- The project's `.syscfg` file (SysConfig projects for MSPM0 and MSPM33 use the
  `/ti/driverlib/...` modules). AM13 SDK projects use another SysConfig model: not covered.
- The workspace venv is active and a build of the target board exists, any app (the TI hello
  sample is fine): the script reads that build's devicetree to find the real node and pin names.
  Build it with `west build -p always -b <board> <workspace>/ti-zephyr/samples/<hello sample>`
  (skill `ti-zephyr-build` if installed).

## Steps

1. Convert the configuration:
   ```
   scripts/syscfg2overlay.py -d <hello-build-dir> <project>.syscfg -o app.overlay
   ```
   For every UART, I2C and SPI instance it writes `status = "okay"`, the parent unicomm node on
   MSPM33, `pinctrl-0` with the Zephyr pin groups for the SysConfig pins, `current-speed` (UART;
   SysConfig's default 9600 when the file does not set it) and `clock-frequency` (I2C; Standard
   100 kHz, Fast 400 kHz, FastPlus 1 MHz). It then prints what to do by hand:
   - the `prj.conf` lines (`CONFIG_SERIAL`, `CONFIG_I2C`, `CONFIG_SPI`, `CONFIG_GPIO`);
   - each GPIO pin as `gpios = <&gpiob 22 ...>`, for `gpio-leds`/`gpio-keys` or a custom property;
   - pins with no matching group (none are invented);
   - modules not converted (TIMER, ADC, DMA, CRC, ...) with the Zephyr API to use.
2. Put the overlay in the app as `boards/<board>.overlay` (create the `boards/` folder; skill
   `ti-zephyr-new-app` makes it, if installed), add the `prj.conf` lines, and build. Check the
   result in `build/zephyr/zephyr.dts` (skill `ti-zephyr-devicetree-pinctrl` if installed).
3. Rewrite the code with the reference tables: `SYSCFG_DL_init()` goes away, `DL_GPIO_setPins`
   becomes `gpio_pin_set_dt`, an `X_IRQHandler` becomes a driver callback, `delay_cycles` becomes
   `k_busy_wait` or `k_sleep`, the `while (1) __WFI();` loop becomes threads that sleep.
4. Run on the board and check each device: `device_is_ready()` returns true for every converted
   node; then test the real traffic (sensor on I2C, loopback on UART).

## Verify

- The app builds with the overlay, and `build/zephyr/zephyr.dts` shows each converted node
  `okay` with the SysConfig pins.
- On the board, `device_is_ready()` is true for each converted device, and the UART runs at the
  SysConfig baud rate (`uart_config_get`).

## Gotchas

- MSPM33 unicomm: SysConfig `UC1_0` is Zephyr `unicomm1_0` (parent) plus `unicomm1_0_uart` /
  `_i2c` / `_spi` (function). Both must be `okay`; the script writes both. One unicomm runs one
  function at a time.
- A converted node conflicts with what the board already uses (the console UART, the LaunchPad
  LEDs): pick another instance in SysConfig, or disable the board's use in the overlay.
- `peripheral.$assign` missing: SysConfig had not fixed the instance (it picks one when it
  generates code). Lock it in SysConfig, save, and rerun.
- SysConfig's clock tree (`SYSCTL`) is not converted: the board devicetree sets the clocks. A
  custom crystal or PLL setting belongs in a custom board (a copy of the LaunchPad's board
  directory built with `-DBOARD_ROOT`; skill `ti-zephyr-custom-board` if installed).
- MSPM0 only: register-level code with no Zephyr API can keep calling `DL_*`
  (`#include <ti/driverlib/dl_*.h>`); on MSPM33 and AM13 the MSP driverlib is not in the build.
