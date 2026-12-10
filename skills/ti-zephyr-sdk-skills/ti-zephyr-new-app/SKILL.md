---
name: ti-zephyr-new-app
description: Create a new Zephyr application for a TI board (MSPM0, MSPM33, AM13, AM62L) outside the SDK tree, so SDK updates never overwrite it - CMakeLists.txt, prj.conf, src/main.c, a twister sample.yaml and a per-board devicetree overlay - then build and run it. Also covers starting from an existing TI or upstream sample, adding source files and per-board config. Use when the user says "create a new Zephyr project", "start my own application", "copy a sample to my folder", "add a source file", or "where do I put my code".
license: BSD-3-Clause
---

# Create a Zephyr application for a TI board

A Zephyr application is a folder with `CMakeLists.txt`, `prj.conf` and sources. It does not
need to live inside the SDK: with the SDK venv active, `west build` finds Zephyr through
`ZEPHYR_BASE`. Keep user code outside `<sdk-install-dir>`, which a reinstall replaces.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Upstream:
`https://docs.zephyrproject.org/latest/develop/application/index.html` (application types,
`CMakeLists.txt`, configuration files).

## Prerequisites

- A ready workspace with the venv active (skill `ti-zephyr-sdk-setup` if installed; otherwise
  `source <workspace>/.venv/bin/activate`).
- The board target (`lp_mspm0g3507`, `lp_mspm0g3519`, `lp_mspm0l2228`, `lp_mspm33c321a`,
  `lp_am13e230`, `am62l_evm/am62l3/a53`).

## Steps

1. Create the app from the template in this skill (refuses a non-empty directory):
   ```
   scripts/new-app.sh ~/work/my-app -b <board-target>
   ```
   It writes:

   | File | Purpose |
   |---|---|
   | `CMakeLists.txt` | `find_package(Zephyr)` and the source list |
   | `prj.conf` | Kconfig options for all boards |
   | `src/main.c` | prints `App started on <board>` |
   | `sample.yaml` | lets `twister` build and run it (console harness on that line) |
   | `boards/<board>.overlay` | devicetree changes for that board only (`/` in the target becomes `_`) |

2. Build and run it like any other app (skills `ti-zephyr-build`, `ti-zephyr-flash` if installed;
   otherwise these commands):
   ```
   west build -p always -b <board-target> ~/work/my-app -d ~/work/my-app/build
   west flash -d ~/work/my-app/build
   ```
3. Grow it:
   - More sources: add them to `target_sources(app PRIVATE src/main.c src/other.c)`.
   - Headers: `target_include_directories(app PRIVATE include)`.
   - Kconfig for every board: `prj.conf`. For one board only: `boards/<board>.conf`
     (merged after `prj.conf`).
   - Devicetree for one board: `boards/<board>.overlay`.

## Start from an existing sample instead

Copy the sample folder out of the tree, then build the copy:

```
cp -r "$TI_ZEPHYR_ROOT/ti-zephyr/samples/drivers/pwm" ~/work/my-pwm      # TI sample
cp -r "$TI_ZEPHYR_ROOT/zephyr/samples/basic/blinky" ~/work/my-blinky     # upstream sample
```

TI samples are under `ti-zephyr/samples/` (the hello sample is `hello_world` in SDK 01.00.00.02,
`hello_ti` on `next`) and `ti-zephyr/applications/`. Upstream samples are under
`zephyr/samples/`; check that the board supports what the sample needs (`supported:` in
`zephyr/boards/ti/<board>/<board>.yaml`, or the `platform_allow` of the sample's
`sample.yaml`/`testcase.yaml`).

## Verify

- `west build` ends with `Generating files from .../zephyr.elf for board: <board>`.
- A board overlay was used: the build log prints `Found devicetree overlay: .../boards/<board>.overlay`,
  and the nodes it adds show up in `build/zephyr/zephyr.dts` with a comment naming the overlay.
- After flashing, the console prints `App started on <board>/<soc>`.

## Gotchas

- `find_package(Zephyr)` fails: the venv is not active, so `ZEPHYR_BASE` is unset.
- The overlay or `.conf` in `boards/` is ignored: the file name must match the board target
  with `/` replaced by `_`, and the build needs `-p always` after adding it.
- `project()` names with dashes or spaces break CMake; `new-app.sh` turns them into `_`.
- A copied sample with `platform_allow` lists only its original boards: twister skips it on
  others until the target is added.
