---
name: ti-zephyr-sdk-setup
description: Install or locate the TI Zephyr SDK for MSPM0, MSPM33, AM13 or AM62L and get a shell that can build. Covers the ti.com installer (.run, then `source setup_env.sh` once, then activate `.venv` in every terminal) and a west workspace built from the TexasInstruments/ti-zephyr GitHub manifest (venv, `west init -m`, `west update`, `west sdk install`). Checks host packages, Python >= 3.12, venv, west and toolchain with a read-only script. Use when the user says "install the Zephyr SDK", "set up the SDK", "west not found", "ZEPHYR_BASE is not set", or before the first build.
license: BSD-3-Clause
---

# TI Zephyr SDK setup

Gets the user to a terminal where `west build` works, for either kind of workspace:

| Kind | How the user got it | Toolchain | OpenOCD for AM13/MSPM33 |
|---|---|---|---|
| `installer` | `<soc>_zephyr_sdk_<version>-linux-x64-installer.run` from ti.com | bundled in `toolchain/` | bundled, works as is |
| `clone` | `west init -m https://github.com/TexasInstruments/ti-zephyr` | `west sdk install` | the user builds `ti-openocd` branch `ti-zephyr` (step 5) |

`scripts/ti-zephyr-env.sh` tells them apart (an installer tree has `setup_env.sh` and `toolchain/`).

## Docs

Rules in [references/docs-usage.md](references/docs-usage.md). Pages:
`getting_started/<family>/download_install_setup` (installer) and
`getting_started/<family>/developer_setup_guide` (GitHub workspace).

## Prerequisites

- Ubuntu 22.04 or later on x86_64 (the docs target 24.04). Windows has a separate `.exe`
  installer and `setup_env.ps1`; these skills cover Linux only.
- About 3 GB free per installed SDK. Internet access: `setup_env.sh` downloads Python packages
  and west modules (set `https_proxy` behind a proxy).

## Path A: SDK installer (recommended for customers)

1. Download the Linux installer for the family from ti.com (one SDK per family; it cannot build
   for another family):

   | Family | Download page | Installer file |
   |---|---|---|
   | MSPM0 | `https://www.ti.com/tool/download/MSPM0-ZEPHYR-SDK` | `mspm0_zephyr_sdk_<ver>-linux-x64-installer.run` |
   | MSPM33 | `https://www.ti.com/tool/download/MSPM33-ZEPHYR-SDK` | `mspm33_zephyr_sdk_<ver>-linux-x64-installer.run` |
   | AM13 | `https://www.ti.com/tool/download/AM13E2X-ZEPHYR-SDK` | `am13e2x_zephyr_sdk_<ver>-linux-x64-installer.run` |
   | AM62L | `https://www.ti.com/tool/download/AM62L-ZEPHYR-SDK` | `am62l_zephyr_sdk_<ver>-linux-x64-installer.run` |

   Each is about 1 GB. Check the file against the SHA-256 shown on the download page:
   `sha256sum <file>.run`.
2. Install. Graphical: `chmod +x <file>.run && ./<file>.run`, accept the default
   `~/ti/<soc>_zephyr_sdk_<version>`. Without a display, run it unattended:
   `./<file>.run --mode unattended --prefix ~/ti/<soc>_zephyr_sdk_<version>`
   (`./<file>.run --help` lists the options of the installer version you have).
3. Run the setup once, from bash:
   ```
   cd ~/ti/<soc>_zephyr_sdk_<version>
   source setup_env.sh
   ```
   It checks host packages (it prints the `sudo apt-get install ...` line and stops if some are
   missing; it never installs them itself), checks Python >= 3.12, creates `.venv`, installs
   west and Zephyr's Python requirements, relocates the bundled host tools, registers the west
   workspace and makes the venv set `ZEPHYR_BASE` and `ZEPHYR_SDK_INSTALL_DIR`. It is safe to run
   again after a failure; the error lines say how to fix each step.
4. In every new terminal: `source ~/ti/<soc>_zephyr_sdk_<version>/.venv/bin/activate`.

Ask before running anything with `sudo`: show the command `setup_env.sh` printed and let the
user run it.

## Path B: workspace from GitHub (no installer)

Follow `getting_started/<family>/developer_setup_guide`. In short:

1. Host packages (ask first, needs sudo):
   `sudo apt install --no-install-recommends git cmake ninja-build gperf ccache dfu-util device-tree-compiler wget python3-dev python3-venv python3-tk xz-utils file make gcc gcc-multilib g++-multilib libsdl2-dev libmagic1`
2. Workspace:
   ```
   python3 -m venv ~/zephyrproject/.venv && source ~/zephyrproject/.venv/bin/activate
   pip install west
   west init -m https://github.com/TexasInstruments/ti-zephyr --mr <tag> ~/zephyrproject
   cd ~/zephyrproject && west update --narrow -o=--depth=1
   west packages pip --install
   west zephyr-export
   ```
   Use a release tag for `<tag>` (list them with
   `git ls-remote --tags https://github.com/TexasInstruments/ti-zephyr`); `next` is the moving
   development branch.
3. Toolchain: `cd ~/zephyrproject/zephyr && west sdk install --version 1.0.1` (the version the
   installer ships).
4. AM62L also needs `west blobs fetch hal_ti` before the first build.
5. AM13 or MSPM33: build OpenOCD from `TexasInstruments/ti-openocd` branch `ti-zephyr`
   (`git submodule update --init jimtcl`, `./bootstrap`,
   `./configure --enable-internal-jimtcl --enable-xds110 --enable-cmsis-dap --disable-jlink`,
   `make`, then `sudo make install` with the user's confirmation). Skill `ti-zephyr-flash` has the
   full steps, if installed.

## Verify

Run the read-only check (exit 0 means ready to build):

```
scripts/check-workspace.sh <workspace-root>
```

It prints the install type, family, SDK and Zephyr versions, and OK/WARN/FAIL lines for host
commands, Python, venv, west, toolchain and OpenOCD. Then, with the venv active:
`west list zephyr` prints the Zephyr path inside the workspace.

## Gotchas

- `setup_env.sh` must be sourced from bash. `sh setup_env.sh` or zsh fails at the first line.
- Python older than 3.12 (Ubuntu 22.04 ships 3.10): install `python3.12 python3.12-venv`
  (deadsnakes PPA on 22.04) and run `source setup_env.sh -p python3.12`.
- Another venv already active: `setup_env.sh` installs into it and warns. Run `deactivate`
  first so the SDK gets its own `.venv`.
- "Install path too long" during host-tool relocation: move the SDK to a shorter path such as
  `~/ti/zephyr_sdk` and run `setup_env.sh` again.
- `west` refuses to work inside another west workspace: do not install the SDK under a
  directory that already has `.west/` higher up.
- Build fails in `gen_kobject_list.py` with `No module named 'elftools'`: the venv is not active
  (a system Python is used). Activate `.venv` and rebuild.
- An installer SDK and a clone can live side by side; each terminal uses the one whose venv
  is active.
