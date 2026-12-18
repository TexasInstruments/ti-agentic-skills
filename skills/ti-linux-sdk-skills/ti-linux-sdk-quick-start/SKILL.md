---
name: ti-linux-sdk-quick-start
description: Entry point for TI Processor SDK Linux work. Routes by the user's situation to first boot from a prebuilt image, SDK discovery and setup, Yocto or source builds, deployment and diagnostics; asks only for the next missing input. Use for getting started, first boot, setting up a board, choosing a device or Linux SDK, or any TI Linux request that does not name a specific skill.
license: BSD-3-Clause
---

# TI SDK quick start (router)

Single entry point for TI Linux work. Device values come from `Rules.make` through
`scripts/ti-sdk-env.sh` when an SDK is installed; no SDK is needed to find or boot a prebuilt image.

## Docs (MCP)

Rules in [references/mcp-usage.md](references/mcp-usage.md): pass `device`, `os` and
`version` explicitly on every `ti_processor_sdk_docs_*` call; `device` comes from
`$TI_DOCS_DEVICE` (set by `scripts/ti-sdk-env.sh`) or the profile `docs.device`, never the default;
`version` is `$TI_SDK_VERSION_DOCS` if `ti_processor_sdk_docs_list_versions` has it, else `latest`
(tell the user the pages may lag the SDK). Before `ti-linux-sdk-setup` has run, use the first two calls
below to find the key; ask the user if it is ambiguous.

- `ti_processor_sdk_docs_list_variants()` - confirm the device key exists for `os=linux`.
- `ti_processor_sdk_docs_search(query="SDK overview getting started", device=$TI_DOCS_DEVICE, os="linux", version=...)`,
  then read the returned path and cite it.

## Pick the path from the situation

Detect the situation from the request and from what exists on disk (`$TI_SDK_ROOT`,
`$PROCESSOR_SDK_LINUX`, `Rules.make` in the cwd or a parent). Do not ask who the user is. If the
request is unclear, ask one question: boot a board, build from source, customize hardware, or choose
a device.

| Situation | Path |
|---|---|
| Wants a board running, or has a board and no SDK | `ti-linux-first-boot` (prebuilt SD image, no installer). Without it, offer the board's official TI download page and the SD card steps in the docs. |
| Wants the SDK installer, sources, or a specific release | `ti-linux-sdk-setup` |
| Wants a custom or from-source image, a Yocto build, or an upstream (mainline) kernel | `ti-linux-yocto-build` (works without an SDK; flavour and release choice are in its references) |
| SDK installed and a task named | the phase skill in the table below |
| Compares or selects devices | Show the docs catalog (`ti_processor_sdk_docs_list_variants`) as documentation variants and each device's `list_downloads`. Do not rank devices from memory. |
| Offline, behind a proxy, or MCP missing | Give the official TI page URLs and manual steps from the docs; never depend on the MCP. |
| Host is not x86_64 Ubuntu | Flashing and the serial console work from most hosts. The SDK installer needs x86_64 Linux, and TI documents Ubuntu 22.04: say which steps are affected. |

Reuse everything the user already said. Ask only for the next missing input, at the step that needs it:
device or board for discovery, a destination and artifact choice for downloads, and the exact disk for
any write. Never ask for board IP, serial settings, boot medium or security mode for a prebuilt-image
boot. Writing a disk and running an installer always need explicit confirmation first. State facts about
the host only from commands you ran (`/etc/os-release`, `lsblk`, `df`), never by inference such as a
distro from a kernel version.

Record only supplied or verified answers in a copy of [assets/target-profile.yaml](assets/target-profile.yaml).
Profile contract (user-chosen values only; SOC, PLATFORM, ARCH, U-Boot machine, DTB prefix and
toolchain are NOT stored, they are read from the SDK):

| Key | Required | Values |
|---|---|---|
| `sdk.root` | yes | absolute SDK path |
| `board.ip`, `board.user` | no | target address, ssh user (`root` in the template) |
| `board.serial.port` | no | serial device (e.g. `/dev/ttyUSB0`, `COM3`) |
| `board.serial.baud` | no | baud rate (default `115200`) |
| `board.serial.program` | no | terminal program (`screen`, `minicom`, `picocom`, `cu`) |
| `board.boot_medium` | for deploy | `sd`, `emmc`, `tftp`, `nfs` |
| `board.security_mode` | for boot binaries | `gp`, `hs-fs`, `hs` |
| `docs.device`, `docs.version` | no | override of the MCP device key; MCP version (`latest` unless `list_versions` has the SDK version) |

## Skills by phase

| Phase | Skill | Use it for |
|---|---|---|
| 0 First boot | `ti-linux-first-boot` | prebuilt SD image to a booted board, no SDK |
| 1 Setup | `ti-linux-sdk-setup` | install/locate SDK, host check, toolchain, env vars, MCP check |
| | `ti-linux-generate-kb` | generate `$TI_KB` / `$TI_FACTS_JSON` (per-device facts) from the SDK; run when they are unset |
| 2 Customize | `ti-linux-gpio-pinmux` | pin muxing and GPIO |
| | `ti-linux-device-tree-overlay` | device tree overlays |
| | `ti-linux-customize-clocks` | CPU frequency scaling and resume-latency constraints |
| | `ti-linux-resource-partition` | K3 resource partitioning tool |
| | `ti-linux-custom-board-port` | porting to a custom board |
| | `ti-linux-yocto-custom-dt` | custom device tree in a Yocto build |
| 3 Build | `ti-linux-build-source` | kernel, DTBs, U-Boot from SDK sources (no bitbake) |
| | `ti-linux-yocto-build` | Yocto (bitbake) image build |
| | `ti-linux-kernel-module` | out-of-tree kernel modules |
| | `ti-linux-boot-chain` | rebuild or choose boot binaries (tiboot3, tispl, u-boot.img) |
| 4 Deploy | `ti-linux-deploy-image` | SD card, eMMC, TFTP/NFS, uEnv.txt |
| | `ti-linux-remoteproc`, `ti-linux-pru` | run firmware on remote cores or PRUs (only if the device has them: check `$TI_KB`) |
| 5 Validate | `ti-linux-diagnostic` | read-only health snapshot of the running board |

Use only the phases the goal needs; do not force the rest. If a skill is not installed, give the user
a manual path from the official documentation. After an SDK is installed, report its facts and suggest
`ti-linux-generate-kb` if `$TI_KB` is unset.

## Verify

- `echo "$TI_SOC $TI_SDK_VERSION $TI_DOCS_DEVICE"` is non-empty after `ti-linux-sdk-setup`, and `[ -f "$TI_KB" ]`.
- Each available phase hand-off names its skill; when absent, offer an official documentation path.

## Troubleshooting

- No SDK yet: use `ti-linux-sdk-setup` if installed; otherwise offer the official TI page.
- MCP not reachable: say so; continue from the SDK on disk (Rules.make, Makefile, kernel DTS).
- Unsure which skill fits: read the `description` line of each installed skill's `SKILL.md`.
- Board misbehaves after Deploy: `ti-linux-diagnostic`; no boot output at all: `ti-linux-boot-chain`.
