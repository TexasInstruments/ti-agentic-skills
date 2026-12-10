---
name: ti-zephyr-board-facts
description: Generate or refresh the per-board knowledge base for a TI Zephyr board (MSPM0, MSPM33, AM13, AM62L) from the installed SDK - SoC and CPU, FPU, memories, clock, console, flash runner, supported features, every peripheral with its default status and pins, aliases, Kconfig defaults, and the TI samples and tests that support the board - as Markdown and JSON. Facts come from a real build of the board, never from memory. Use after installing the skills, when the SDK changed, when another skill needs a board fact ("which UART is the console", "does it have an FPU", "which peripherals are off by default", "which samples run on this board"), or when .claude/ti-zephyr-facts/<board>.md is missing.
license: BSD-3-Clause
---

# Board knowledge base

Board facts are never hand-written. `scripts/gen-board-facts.py` builds the TI hello sample
once for the board and reads what Zephyr resolved, then writes `<board>.md` (for reading) and
`<board>.json` (for scripts) under `.claude/ti-zephyr-facts/`. Re-run it when the SDK changes.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). The knowledge base holds what the
installed SDK contains; use `board_support/<family>/index` for meaning (board layout, jumpers),
not to fill gaps in the facts.

## Prerequisites

- The workspace venv is active (`west` works; `ZEPHYR_BASE` is set). `source scripts/ti-zephyr-env.sh`
  returns 0.
- The board target. One board per run; the SDK of a family only has that family's boards.

## Steps

1. Generate (takes one build, about 15 s on an MCU):
   ```
   python3 scripts/gen-board-facts.py -b <board-target>
   ```
   Options: `--out-dir DIR` (default `.claude/ti-zephyr-facts`), `--build-dir DIR`,
   `--no-build` (reuse the build from a previous run; it must be for the same board).
2. Read `.claude/ti-zephyr-facts/<board>.md` (`/` in the target becomes `_`). Sections:

   | Section | Source |
   |---|---|
   | Board: SoC, CPU, FPU, clock, console, flash runner, OpenOCD config | `.config`, devicetree, `runners.yaml` |
   | Supported features (what twister may test) | board YAML `supported:` |
   | Memories (real sizes and addresses) | devicetree |
   | Chosen nodes and aliases (`led0`, `sw0`, `watchdog0`, ...) | devicetree |
   | Peripherals: label, `okay`/`disabled`, compatible, default pin groups | devicetree (`zephyr.dts`) |
   | Kconfig defaults of the board | `.config` |
   | TI samples and tests that list the board in `platform_allow` | `ti-zephyr/**/sample.yaml`, `testcase.yaml` |

3. Scripts: parse the JSON. Layout: `meta{board, workspace, workspace_type, sdk_version,
   zephyr_version, generated}`, `board_yaml{name, ram, flash, supported[]}`,
   `dt{chosen{}, aliases{}, cpus[], memories[], peripherals[{label, compatible, status, pins[]}]}`,
   `kconfig{}`, `runners{}`, `tests[]`. Example:
   `jq -r '.dt.peripherals[] | select(.status=="disabled") | .label' .claude/ti-zephyr-facts/lp_mspm0g3507.json`.

## Verify

- The command prints the paths of the `.md` and `.json` files and exits 0.
- The header line names the workspace, SDK and Zephyr version you expect.
- Spot-check one fact against the tree, e.g. the console label against
  `zephyr/boards/ti/<board>/<board>.dts` (`zephyr,console`).

## Gotchas

- "RAM / flash for twister" is the board YAML value twister uses to filter tests, not the chip's
  size. Real sizes are under Memories (AM62L: the YAML says 2048 KB and no flash; the devicetree
  has DDR, 64 KB on-chip SRAM and a 64 MB OSPI window).
- The facts describe the default build. A peripheral listed `disabled` exists and can be enabled
  with an overlay: `&<label> { status = "okay"; };` in `boards/<board>.overlay` (skill
  `ti-zephyr-devicetree-pinctrl` covers pins, if installed).
- Facts of one board do not carry over to another, even in the same family (`lp_mspm0g3507` and
  `lp_mspm0l2228` differ in memory and peripherals). Generate per board.
- The build fails: the workspace is not ready (venv not active: `source <workspace>/.venv/bin/activate`;
  skill `ti-zephyr-sdk-setup` checks the rest, if installed), or the board target is not in this SDK.
