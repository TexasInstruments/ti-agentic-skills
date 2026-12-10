---
name: ti-zephyr-sdk-quick-start
description: Entry point and router for TI Zephyr SDK work on MSPM0, MSPM33, AM13 and AM62L. Gathers the few inputs every other skill needs (SDK or workspace path, board target, serial port), records them in a profile, and sends the user through Setup, Develop, Build, Flash and Verify by naming the skill for each phase. Use at the start of a session, or when the user says "get started with Zephyr", "set up my LaunchPad", "run hello world on my TI board", or is unsure which skill applies.
license: BSD-3-Clause
---

# TI Zephyr SDK quick start (router)

This skill does no work itself. It collects inputs, records them in a profile, and hands off to
the skill that owns each phase. Workspace facts (installer or west clone, SoC family, versions,
toolchain, OpenOCD) are never asked: `scripts/ti-zephyr-env.sh` reads them from disk.

Supported families and board targets:

| Family | Board targets |
|---|---|
| MSPM0 | `lp_mspm0g3507`, `lp_mspm0g3519`, `lp_mspm0l2228` |
| MSPM33 | `lp_mspm33c321a` |
| AM13 | `lp_am13e230` |
| AM62L | `am62l_evm/am62l3/a53` |

Other TI boards in the tree (CC23xx, CC27xx, CC35xx) are not covered by these skills yet; say so
instead of improvising.

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md): prefer the docs in the user's own
tree, else the published page for the family, and cite what you used.

## Questions to ask (keep it to these four)

Ask them together, once. Do not infer answers from directory names or earlier sessions.

1. Workspace: the installed SDK directory (`~/ti/<soc>_zephyr_sdk_<version>` by default), a west
   workspace cloned from GitHub, or "not installed yet".
2. Board target from the table above.
3. Serial console port (for example `/dev/serial/by-id/...-if00` or `/dev/ttyUSB0`), or "find it".
4. Is more than one board connected to this host? (If yes, the flash step needs the probe serial.)

AM62L only: also ask whether it boots Zephyr directly from the SD card or through U-Boot.

Record the answers in a copy of [assets/target-profile.yaml](assets/target-profile.yaml), saved
as `.claude/target-profile.yaml` in the user's working directory.

| Key | Required | Values |
|---|---|---|
| `sdk.root` | yes | absolute path of the SDK install dir or west workspace |
| `board.target` | to build | west board target |
| `board.probe_serial` | with several boards | debug probe serial |
| `board.serial.port`, `.baud`, `.program` | to verify | console device, 115200, terminal program |
| `board.boot_medium` | AM62L | `sd` or `uboot` |
| `app.path`, `app.build_dir` | no | application folder (default: the TI hello sample, `ti-zephyr/samples/hello_world` or `hello_ti` depending on the version), build dir |

## Phases and the skill that owns each

| Phase | Skill | Use it for |
|---|---|---|
| 1 Setup | `ti-zephyr-sdk-setup` | install or locate the SDK, run `setup_env.sh`, activate the venv; or build a workspace from GitHub |
| | `ti-zephyr-board-facts` | generate `$TI_ZEPHYR_KB` (board facts: console, pins, peripherals, memories, supported samples); run when it is unset |
| 2 Develop | `ti-zephyr-new-app` | create the user's own application outside the SDK, or copy a sample to start from |
| | `ti-zephyr-kconfig` | set options, explain "Aborting due to Kconfig warnings" |
| | `ti-zephyr-devicetree-pinctrl` | enable or re-pin a peripheral with an overlay |
| 3 Build | `ti-zephyr-build` | `west build` for the board, overlays and config fragments, reading build errors |
| 4 Flash | `ti-zephyr-flash` | `west flash` per family; AM62L SD card or U-Boot boot |
| 5 Verify | `ti-zephyr-serial-console` | find the console, capture the boot banner |
| | `ti-zephyr-twister` | run tests or samples build-only or on hardware, read the results |

Run them in order the first time. Develop is optional (skip it to run the hello sample); Build,
Flash and Verify repeat after each change. If a skill listed here is not installed, say so and
point the user at the matching docs page instead.

Board facts: with `TI_BOARD=<target>` set, `scripts/ti-zephyr-env.sh` sets `$TI_ZEPHYR_KB` (Markdown)
and `$TI_ZEPHYR_FACTS_JSON` when `.claude/ti-zephyr-facts/<board>.md` exists. Read it before
answering board questions; do not copy facts from another board.

## Steps

1. Ask the questions; wait for the answers.
2. Write the profile. Hand `sdk.root` to `ti-zephyr-sdk-setup`.
3. After setup, report what `scripts/ti-zephyr-env.sh` found:
   `echo "$TI_ZEPHYR_TYPE $TI_ZEPHYR_FAMILY $TI_ZEPHYR_VERSION $TI_ZEPHYR_BASE_VER"`.
   If the family does not match the board target, stop: an MSPM0 SDK cannot build for AM13.
   If `$TI_ZEPHYR_KB` is empty (with `TI_BOARD` set), run `ti-zephyr-board-facts` once.
4. Ask which phase to start with, then invoke that skill. After Build go to Flash, after Flash
   go to Verify.

## Verify

- `source scripts/ti-zephyr-env.sh` returns 0 and `TI_ZEPHYR_TYPE` is `installer` or `clone`.
- Each hand-off names a skill from the table.

## Troubleshooting

- No SDK yet: `ti-zephyr-sdk-setup` covers the ti.com installer and the GitHub workspace.
- Unsure which skill fits: read the `description` line of each installed skill's `SKILL.md`.
- No output after flashing: `ti-zephyr-serial-console` (wrong port, listener started too late).
