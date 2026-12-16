---
name: ti-linux-sdk-quick-start
description: Entry point for TI Processor SDK Linux work. Routes release discovery, SDK setup, build, deployment and diagnostics by user intent; asks only for inputs needed for the next step. Use for getting started, setting up a board, or choosing a Linux SDK.
license: BSD-3-Clause
---

# TI SDK quick start (router)

This skill routes by the user's current goal. Reuse details already supplied or observed; ask only
for information needed for the next action. SDK-derived device values come from `Rules.make`
through `scripts/ti-sdk-env.sh` when an SDK is installed; do not require an installed SDK to
check available software releases.

## Docs (MCP)

Rules in [references/mcp-usage.md](references/mcp-usage.md): pass `device`, `os` and
`version` explicitly on every `ti_processor_sdk_docs_*` call; `device` comes from
`$TI_DOCS_DEVICE` (set by `scripts/ti-sdk-env.sh`) or the profile `docs.device`, never the default;
`version` is `$TI_SDK_VERSION_DOCS` if `ti_processor_sdk_docs_list_versions` has it, else `latest`
(tell the user the pages may lag the SDK). Before `ti-linux-sdk-setup` has run, use the first two calls
below to find the key; ask the user if it is ambiguous.

- `ti_processor_sdk_docs_list_variants()` - confirm the device key exists for `os=linux`.
- `ti_processor_sdk_docs_search(query="SDK overview getting started", device=$TI_DOCS_DEVICE, os="linux", version=...)`
- `ti_processor_sdk_docs_search(query="download and install the SDK", device=$TI_DOCS_DEVICE, os="linux", version=...)`
  then read the returned path and cite it.

## Prerequisites

- A Linux x86_64 host for the Linux SDK installer; release discovery does not require an SDK.
- A board and serial console are needed only for board deployment or validation.

## Gather inputs when needed

- **Unclear goal:** ask what the user wants to do. If the SDK is not installed, use
  `ti-linux-sdk-setup` if installed; otherwise offer the official TI download page and ask for the
  device. Do not ask for networking or serial details for release discovery.
- **Release check or download:** use `ti-linux-sdk-setup` if installed; otherwise offer the
  official TI download page.
- **Installation:** ask for an SDK path or download destination only when missing; keep the user's
  chosen artifact and request. Do not invent a board or distribution.
- **Deploy or validate:** ask for boot medium, serial settings, board IP, security mode or disk
  only when relevant to the selected method. Identify the disk and obtain explicit confirmation
  before destructive writes. Unknown optional values can stay unset.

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

## Phases and the skill that owns each

| Phase | Skill | Use it for |
|---|---|---|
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

Use only the phases relevant to the user's goal; a prebuilt SD image need not be rebuilt. Pick
SDK sources (`ti-linux-build-source`) or Yocto (`ti-linux-yocto-build`) only when a build is needed.
If a skill is not installed, give the user a manual path using the official documentation.

## Steps

1. Determine the current goal from the request. If unclear, ask one question about the goal.
2. Gather only missing information needed for that goal; use the phase skill if installed. If it is
   unavailable, provide the relevant official documentation or a manual path instead.
3. After an SDK is installed, report detected SDK facts when relevant and suggest knowledge-base
   generation if needed. For deployment, require confirmation before any destructive action.
4. Do not force unrelated phases after completing the user's request.

## Verify

- `echo "$TI_SOC $TI_SDK_VERSION $TI_DOCS_DEVICE"` is non-empty after `ti-linux-sdk-setup`, and `[ -f "$TI_KB" ]`.
- Each available phase hand-off names its skill; when absent, offer an official documentation path.

## Troubleshooting

- No SDK yet: use `ti-linux-sdk-setup` if installed; otherwise offer the official TI page.
- MCP not reachable: say so; continue from the SDK on disk (Rules.make, Makefile, kernel DTS).
- Unsure which skill fits: read the `description` line of each installed skill's `SKILL.md`.
- Board misbehaves after Deploy: `ti-linux-diagnostic`; no boot output at all: `ti-linux-boot-chain`.
