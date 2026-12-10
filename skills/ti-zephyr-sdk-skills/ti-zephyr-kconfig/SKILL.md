---
name: ti-zephyr-kconfig
description: Set and check Zephyr Kconfig options for a TI board (MSPM0, MSPM33, AM13, AM62L) - prj.conf, per-board .conf, config fragments and menuconfig/guiconfig - and explain why an option did not stick. A read-only script turns the build's Kconfig warnings into one line per option (undefined symbol, a missing dependency to enable, or a hardware feature the board does not have such as CPU_HAS_FPU) and reads final values from build/zephyr/.config. Use when the user says "enable logging", "turn on I2C", "Aborting due to Kconfig warnings", "my CONFIG option is ignored", "was assigned the value y but got the value n", or "open menuconfig".
license: BSD-3-Clause
---

# Kconfig for TI boards

Kconfig options (`CONFIG_...`) select what is compiled in. The final values of a build are in
`<build-dir>/zephyr/.config`; that file, not `prj.conf`, is the truth.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Upstream:
`https://docs.zephyrproject.org/latest/build/kconfig/setting.html` (where values come from) and
the option search `https://docs.zephyrproject.org/latest/kconfig.html`.

## Where options are set

Later sources override earlier ones:

| Source | Scope |
|---|---|
| `zephyr/boards/ti/<board>/<board>_defconfig` | board defaults (read-only, part of the SDK) |
| `<app>/prj.conf` | the application, every board |
| `<app>/boards/<board>.conf` | the application, one board (`/` in the target becomes `_`) |
| `-DEXTRA_CONF_FILE=a.conf;b.conf` | extra fragments for one build |
| `-DCONFIG_X=y` on the `west build ... --` line | one option, one build |

Change `prj.conf` or add a `.conf`, then rebuild with `-p always` so stale values are not kept.

## Steps

1. Set the option in `prj.conf` (one `CONFIG_X=y` per line, no spaces around `=`), rebuild.
2. If the build stops with `error: Aborting due to Kconfig warnings`, save the output and explain it:
   ```
   west build -p always -b <board> <app> 2>&1 | tee build.log
   scripts/kconfig-why.py build.log
   ```
   One line per option, with the fix:

   | Kind | Example | Fix |
   |---|---|---|
   | undefined symbol | `CONFIG_NOT_A_REAL_OPTION` | spelling, or the option does not exist in this Zephyr version |
   | missing dependency | `CONFIG_I2C_TARGET` needs `I2C` | add the listed `CONFIG_` option too (`CONFIG_I2C=y`) |
   | disabled devicetree node | `CONFIG_I2C_MSPM0` needs `DT_HAS_TI_MSPM0_I2C_ENABLED` | set `status = "okay"` on the node in `boards/<board>.overlay` (skill `ti-zephyr-devicetree-pinctrl` if installed) |
   | hardware feature | `CONFIG_FPU` needs `CPU_HAS_FPU` on `lp_mspm0g3507` (Cortex-M0+) | not fixable in `prj.conf`: drop it, or use a board that has it |

   `CPU_HAS_*`, `SOC_*` and `HAS_*` come from the SoC: nothing in the app can turn them on.
   `DT_HAS_<compatible>_ENABLED` comes from the devicetree: an overlay can.
3. Check final values of a finished build:
   ```
   scripts/kconfig-why.py -d <build-dir> CONFIG_LOG CONFIG_I2C
   ```
4. Browse and search interactively (needs a terminal; the agent cannot drive it, so let the
   user run it): `west build -t menuconfig` (text) or `west build -t guiconfig` (window). `/`
   searches; the help screen of an option shows its `depends on` and what selects it. Changes
   made there only last until the next pristine build; copy them to `prj.conf`.

## Verify

- The build finishes without `Kconfig warnings`.
- `scripts/kconfig-why.py -d <build-dir> CONFIG_X` prints `CONFIG_X=y` (or the value you set).

## Gotchas

- A peripheral in the board devicetree does not mean its driver is on: Zephyr builds a driver
  only when the app enables its subsystem. `lp_mspm0g3507` has GPIO nodes and an LED, yet
  `CONFIG_GPIO` stays `n` until `prj.conf` sets `CONFIG_GPIO=y`.
- `CONFIG_X=y` in `prj.conf` is a request: Kconfig turns it back to `n` when a dependency is
  missing. Zephyr treats that as an error, which is why the build aborts.
- A long `Check these unsatisfied dependencies` list made of other vendors' SoCs is normal; the
  generic term is usually the last one (`... || CPU_HAS_FPU`).
- Comments must be on their own line (`# ...`). A `#` after a value is not allowed.
- Values set in `menuconfig` disappear on `-p always`.
