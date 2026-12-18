---
name: ti-linux-sdk-setup
description: Discover TI Processor SDK Linux releases and downloads when no SDK is installed, download and verify a selected artifact, or locate an installed SDK, check the build host and load its environment. Use for SDK setup, device and release selection, installer, SD image, SDK path, toolchain, or Rules.make.
license: BSD-3-Clause
---

# SDK setup and environment

Generic for every SDK built on the TI top-level Makefile + `Rules.make` layout. Device values
come from the SDK, never from this file.

## Check a release

For a request such as "check AM62P Linux SDK latest" or a specific release, do this even if an SDK
is installed. Resolve the device against the docs catalog only when needed; AM62P corresponds to
`AM62PX` in that catalog. Ask for clarification only if the mapping is ambiguous. Call
`ti_processor_sdk_docs_list_downloads(device=..., version="latest")`, or the requested exact
version. A latest check does not need a separate version-list call or a board model.

Show the release version, date and source page, followed by a **complete table with one row per
returned entry**. Include the exact name, description, displayed size, download URL and full
SHA-256; say "unavailable" for a missing field. Include development links and label them as such.
Do not summarize, omit rows, silently pick an artifact, or ask the user to request the table.
For a read-only check, stop after showing the table; ask board or download questions only if the
user wants to proceed. Documentation variants do not guarantee downloadable releases.

## Find software when no SDK is installed

If the user only wants the board to boot, use `ti-linux-first-boot` when installed (prebuilt SD
image, no installer); otherwise continue here.

Skip detection if the user says there is no SDK. Otherwise check `$TI_SDK_ROOT`,
`$PROCESSOR_SDK_LINUX`, the current directory and its parents for `Rules.make`, then
`ls -d "$HOME"/ti-processor-sdk-linux-*` and nothing deeper. If an SDK exists, confirm the path with
the user and continue to Steps. Otherwise:

1. If the user has not named a device, call `ti_processor_sdk_docs_list_variants()` when available.
   Show device and OS candidates as **documentation** variants, not proof of downloads, and ask
   for the device. Do not ask for board variant, goal or distribution until needed.
2. If the user wants available releases, call `ti_processor_sdk_docs_list_versions(device=...)`.
   If they request the latest or a particular release, directly use the release check above; do
   not force another selection. Version discovery is for the Linux SDK page; distributions may
   share a release page or differ across devices. If unavailable or empty, offer manual selection.
3. Show the complete artifact table described above. Confirm board and distribution only before
   choosing an image; do not guess compatibility or treat an installer as an image.
4. Ask the customer to select one artifact and approve its download location. Use only the URL and
   SHA-256 from that same TI release entry:
   ```bash
   python3 scripts/sdk-downloads.py '<TI-artifact-URL>' '<TI-SHA256>' '<new-destination-file>'
   ```
   - The helper refuses existing files, verifies the SHA-256 before saving, and retries transient
     failures up to 3 times.
   - Its 60-second socket timeout is not a total limit: let large downloads finish and do not
     impose a command timeout.
   - If interrupted, report any leftover `.sdk-download-*` partial and ask before removing it.
   - Never run or flash a file whose checksum is missing or mismatched.
   - On download, login or license failure, show the official page and offer a manual download.
     If the MCP is absent, give the official page `https://www.ti.com/tool/download/PROCESSOR-SDK-LINUX-<SOC>`
     (`AM62P`, `AM64X`; 404 means search ti.com) and how to check a download with `sha256sum`, then ask for
     the SDK path or installer location. State host facts only from commands you ran, never from the kernel version.
5. For an installer, guide installation below after separate approval, then locate `Rules.make` and
   continue setup. When the installation is verified, finish by giving the user the workspace setup
   command so the profile and knowledge base pick up the new SDK (see "Hand the SDK to the workspace").
   For an SD image, use `ti-linux-deploy-image` if installed; otherwise consult the
   selected release's TI boot-media instructions. Before any media write, show the exact disk name,
   model and size and obtain explicit confirmation. Guide hardware setup and confirm boot output;
   do not claim success without evidence.

## Hand the SDK to the workspace

After an installer finishes and `Rules.make` is found, do not ask the user for anything more. Take the
command from the "Re-running setup" section of the workspace `CLAUDE.md` (it holds the setup script's
absolute path and the workspace), add `--sdk <directory containing Rules.make>`, and give it to the user to
run. Show it as one bare copy-paste line with no `!` or `$` prefix, for example:

```bash
/path/to/ti-agentic-skills/setup-linux-sdk.sh --workspace ~/ti-linux-workspace --force --sdk ~/ti-processor-sdk-linux-<machine>-<version>
```

Say they can paste it in their own terminal, or type `!` before it at the Claude Code prompt.
Say that `--force` replaces the workspace skills, profile and `.mcp.json`, so local edits there are
lost, and that Claude Code must be restarted afterwards to load them. If that section is missing, tell the
user to run `setup-linux-sdk.sh --workspace <this directory> --force --sdk <SDK root>` from their clone of
the ti-agentic-skills repository.

## Docs (MCP)

Follow [references/mcp-usage.md](references/mcp-usage.md): always pass `device`, `os` and
`version` explicitly (never the defaults). `device` is `$TI_DOCS_DEVICE`, `os` is `linux`,
`version` is `$TI_SDK_VERSION_DOCS` if `ti_processor_sdk_docs_list_versions(device=$TI_DOCS_DEVICE)`
lists it, else `latest` (MCP lags the SDK: say so). Where a page and the SDK disagree, the SDK wins; report both.

- `ti_processor_sdk_docs_search(query="download and install the SDK installer", device=$TI_DOCS_DEVICE, os="linux", version=...)`
  then read the path the search returns; this page is device-specific (example from the AM62P search:
  `.../AM62PX/linux/Overview/Download_and_Install_the_SDK.html`; yours will differ).
- `query="SDK build using Makefile Rules.make variables"`, then read `linux/Overview/Top_Level_Makefile.html`.
- `query="kernel users guide cross compile environment"`.
Cite the page path you used when you pass on a command.

## Commands that need sudo

You cannot enter a password. For any `sudo` command, give the user the exact command and ask them to run
it in their own terminal (in Claude Code they can type `! <command>`), then continue from its output.
Never run `sudo` yourself.

## Prerequisites

- x86_64 Linux host. The SDK's `bin/setup-host-check.sh` only accepts Ubuntu 22.04 and exits 1
  otherwise (read from the script; it tests the `lsb_release` codename against `jammy`). Docs: the SDK is built and tested on 22.04, other
  distributions are not blocked by the docs but are untested.
- Either the SDK is already installed, or obtain an installer using the discovery flow above.
- `make` (the env library evaluates `Rules.make` with it; it falls back to text parsing without it).

## Steps

1. Install, if needed. Docs: install `file fdisk dosfstools`, then
   ```bash
   chmod +x ./ti-processor-sdk-linux-<machine>-<version>-Linux-x86-Install.bin
   ./ti-processor-sdk-linux-<machine>-<version>-Linux-x86-Install.bin
   ```
   The installer keeps working about a minute after it shows 100% (docs). For unattended
   installation, TI's [container instructions](https://github.com/TexasInstruments/ti-docker-images#steps-to-run-sdk-installer-inside-container)
   document the following command from the desired parent installation directory:
   ```bash
   ./ti-processor-sdk-linux-<machine>-<version>-Linux-x86-Install.bin --prefix . --mode unattended
   ```
   This example is documented for a TI Ubuntu container.
   Verify the download's SHA-256 first, check for an existing installation, and get explicit user
   approval before executing the installer. Do not assume the resulting SDK directory name;
   locate and validate `Rules.make` after installation.

2. Optional host helpers, run from the SDK root. `setup.sh` is interactive and, from reading
   it, prompts in turn for: host packages (`bin/setup-package-install.sh`), NFS rootfs
   (`bin/setup-targetfs-nfs.sh`), TFTP (`bin/setup-tftp.sh`), minicom (`bin/setup-minicom.sh`),
   U-Boot env (`bin/setup-uboot-env.sh`). Each prompt can be skipped. They call `sudo`.
   ```bash
   cd "$TI_SDK_ROOT" && ./setup.sh
   ```
   Details of the network ones: the `ti-linux-deploy-image` skill (`references/network-boot.md`), if installed.

3. Load device values from the SDK (source it; do not execute it):
   ```bash
   export TI_SDK_ROOT=/path/to/ti-processor-sdk-linux-<machine>-<version>   # or cd into the SDK
   source scripts/ti-sdk-env.sh
   ```
   Discovery order: `$TI_SDK_ROOT`, `$PROCESSOR_SDK_LINUX`, then the cwd and its parents.
   Exports: `TI_SOC TI_PLATFORM TI_ARCH TI_UBOOT_MACHINE TI_UBOOT_MACHINE_R5 TI_DTB_PREFIX
   TI_CROSS_COMPILE TI_CROSS_COMPILE_R5 TI_KERNEL_SRC_DIR TI_UBOOT_SRC_DIR TI_SDK_VERSION
   TI_SDK_VERSION_DOCS TI_KERNEL_VERSION TI_DOCS_DEVICE TI_FACTS_DIR TI_KB TI_FACTS_JSON`. Field
   meanings and sources: [references/env-variables.md](references/env-variables.md).
   Per-device facts (boot files, DT identity, remote cores, make targets) are in `$TI_KB` (markdown)
   and `$TI_FACTS_JSON`. If the library warns `no generated facts`, `TI_KB` is empty: run the skill
   `ti-linux-generate-kb`, then re-source. If it warns it cannot derive the docs device key, ask the user
   and confirm with `ti_processor_sdk_docs_list_variants`.

4. Run the host and toolchain check:
   ```bash
   scripts/check-sdk.sh [SDK_ROOT]
   ```
   It runs `bin/setup-host-check.sh`, executes `${CROSS_COMPILE}gcc --version` for the A-core and
   (when `CROSS_COMPILE_ARMV7` exists) R5 toolchains, and checks `make gcc bison flex bc mkimage
   swig python3` plus the python modules the docs list for binman (`jsonschema pyelftools PyYAML
   Mako`). Install what is missing with the docs package list:
   ```bash
   sudo apt-get install build-essential autoconf automake bison flex libgnutls28-dev libmpc-dev \
        libmpcdec6 libmpc3 libmpcdec-dev libssl-dev bc u-boot-tools swig python3 python3-pip
   pip3 install jsonschema pyelftools PyYAML Mako yamllint
   ```

5. Confirm the docs MCP works and matches the SDK:
   - `ti_processor_sdk_docs_list_variants()` must contain `device=$TI_DOCS_DEVICE`, `os=linux`
     (otherwise ask the user for the key; do not guess).
   - `ti_processor_sdk_docs_list_versions(device=$TI_DOCS_DEVICE)`: if `$TI_SDK_VERSION_DOCS` is
     missing, the MCP lags the SDK. Use `version="latest"` and tell the user pages may differ.
   - If the MCP is unreachable, say so and rely on the SDK on disk (Rules.make, Makefile).

6. Record the answers for the other skills (SDK path, board IP, boot medium, security mode) in
   the profile `assets/target-profile.yaml` (user-chosen values only).

## Verify

- `check-sdk.sh` prints `RESULT: OK` and exit status 0.
- `echo "$TI_SOC $TI_PLATFORM $TI_SDK_VERSION"` is non-empty and matches the SDK directory name.
- `[ -f "$TI_KB" ] && echo KB ok`; otherwise run `ti-linux-generate-kb`.
- Build tools do not need `linux-devkit/environment-setup` sourced. Docs: do NOT source an
  `environment-setup` script when calling the top-level Makefile or building the kernel; it
  breaks host-side tools.

## Troubleshooting (from SDK/docs only)

- `Unsupported host Linux. Only Ubuntu 22.04 LTS is supported`: message of
  `bin/setup-host-check.sh` on any other distribution (codename other than `jammy`). The docs say
  other distributions are not blocked, only untested: for those, skip the SDK check and rely on the
  package list in step 4.
- `ti-sdk-env: could not evaluate Rules.make with make`: install `make`; values are then read
  as plain text and `$(...)` references stay unexpanded.
- `Rules.make` contains the install path in `TI_SDK_PATH?=`. If the SDK directory was moved,
  the env library overrides it with the discovered root; the top-level Makefile does not, so run
  `make TI_SDK_PATH=$TI_SDK_ROOT <target>` (command-line values override `?=`).
