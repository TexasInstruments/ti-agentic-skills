---
name: ti-linux-first-boot
description: Boot a TI Sitara board with Linux from a prebuilt SD card image, with no SDK installed. Lists the SD images TI publishes for a device (Yocto, Buildroot, Debian, Jailhouse and others), downloads and verifies the chosen one, writes it to an SD card after explicit disk confirmation, then guides boot switches, serial console and first login. Use for first boot, getting started, "boot my EVM", or trying a distro image. Not for installing the SDK installer or building from source.
license: BSD-3-Clause
---

# First boot from a prebuilt image

Goal: a booted board with evidence, using the fewest steps. No SDK, build host or board IP is needed.
Use `ti-linux-sdk-setup` instead when the user wants the SDK installer, and `ti-linux-yocto-build`
to build an image from source.

## Commands that need sudo

You cannot enter a password. For any `sudo` command, give the user the exact command and ask them to run
it in their own terminal (in Claude Code they can type `! <command>`), then continue from its output.
Never run `sudo` yourself, and never write to a disk the user has not confirmed.

## Docs (MCP)

Follow [references/mcp-usage.md](references/mcp-usage.md): pass `device`, `os="linux"` and `version`
explicitly. Here `device` is the docs key in upper case, for example `AM62PX` or `AM64X` (`am62p` is
rejected), and `version` is the release being booted. Users name a board or part number (AM625, SK-AM62B, BeaglePlay) that may not
equal a docs key. If `list_downloads` returns `not_found`, show the `ti_processor_sdk_docs_list_variants`
candidates and ask which family the board belongs to; the image table names the supported boards.
If the MCP is unavailable, send the user to the device's page at
`https://www.ti.com/tool/download/PROCESSOR-SDK-LINUX-<SOC>` and continue with manual downloads. `<SOC>` is the
SoC name on that site (`AM62P`, `AM64X`, `AM62X`), which can differ from the docs key (`AM62PX`): open the
URL, and if it returns 404 search ti.com for the board's Linux SDK page.

## Steps

Ask one question at a time and only what the next step needs: board, then image, then download
destination. Show the image table of step 2 in the same reply as the first question. Do not run `lsblk` or
look for an SD card or serial port before the download is verified.

1. **Device.** Use the board or SoC the user named. Ask only if none was given, and show
   `ti_processor_sdk_docs_list_variants` candidates as documentation variants.
2. **Images.** Call `ti_processor_sdk_docs_list_downloads(device, version="latest")`; use the release the
   user asked for otherwise. Keep the entries that are SD card images (`.wic.xz`, `.img`, `.img.xz`).
   Leave out the `*-Install.bin` installer and the CI/CD snapshot. Show one table with a row for every
   image entry: full file name, flavour, size and the full 64-character SHA-256. Never shorten a name or
   hash, and never fold entries into a "specialised" row. Order by flavour as the file names state it:
   - Yocto `tisdk-default-image`: TI's reference image, the default choice
   - Buildroot `tisdk-buildroot-sdcard-image`: small image
   - Debian `tisdk-debian-*`: Debian userland
   - `tisdk-jailhouse-image`, `tisdk-display-cluster-image`: specialised images
3. **Choose.** Image file names carry a machine name (for example `am62pxx-evm`), not a board name. Map
   one to the other from the docs page "Supported Platforms and EVMs"
   (`ti_processor_sdk_docs_search(query="supported platforms and EVMs", ...)`; for AM62PX it is
   `devices/AM62PX/linux/Release_Specific_Supported_Platforms_and_Versions.html`). If it lists one board,
   name it and ask one yes/no question: is that your board? Recommend the Yocto default image for it. If
   several boards could match, ask which one the user has, naming the candidates from the page. Never
   guess a board variant: a wrong image does not boot.
4. **Download.** Ask for a destination directory with enough free space (`df -h`), then run, with the URL
   and SHA-256 from the same entry:
   ```bash
   python3 scripts/sdk-downloads.py '<URL>' '<SHA-256>' '<new-file>'
   ```
   It refuses an existing file and verifies the checksum before saving. Do not impose a command timeout.
   If the user cancels, the helper removes its temporary file. List the destination, report any leftover
   `.sdk-download-*` file, and delete it only if the user agrees. If it fails, show the page URL and offer
   a manual download plus `sha256sum -c`.
5. **Write the card.** This erases the card, so the user runs the write (see sudo above). First run
   `lsblk -o NAME,PATH,SIZE,MODEL,TRAN,RM,MOUNTPOINTS` and show the whole-disk path, model, size and
   mountpoints of the candidate. Obtain explicit confirmation of that exact path. Never pick a disk
   yourself, never offer a disk that holds `/`, and never target a partition. The card must be larger
   than the uncompressed image (`xz -l <file>`). Unmount every mounted partition of that disk and stop
   if any unmount fails; never hide unmount errors. Then give the user this command, with the confirmed
   path in place of `/dev/sdX` (checked: `bmaptool` reads `.xz` directly):
   ```bash
   sudo bmaptool copy --nobmap <image> /dev/sdX
   ```
   Without `bmaptool`: `xz -dc <image> | sudo dd of=/dev/sdX bs=4M conv=fsync status=progress` for a
   `.xz` file, or `sudo dd if=<image> of=/dev/sdX bs=4M conv=fsync status=progress` for a raw `.img`;
   then `sync`. Check the user's reported output before moving on.
6. **Boot hardware.** Search the docs for the board's hardware setup or Quick Start Guide:
   `ti_processor_sdk_docs_search(query="<board> EVM hardware setup quick start", ...)` and read it,
   then cite the page. The boot-mode switch settings, power, and USB-UART connection come from that
   page only. Do not state switch positions from memory. If the page only links to a Quick Start Guide,
   fetch that guide with a web fetch tool when you have one; otherwise give the user the board's TI page
   and ask them to read the switch settings from the guide.
7. **Console.** Connect at 115200 8N1 (confirm the baud against the page). Use `ti-linux-serial-console`
   if installed; otherwise suggest `picocom -b 115200 /dev/ttyUSB0` and that the port may differ.
   Boards with a USB-UART expose several ports, so the right one is the one that prints the boot log.
8. **Confirm.** Success means the log shows the kernel booting and a login prompt or shell. Show the
   user the lines that prove it. Without them, report not confirmed and move to troubleshooting.
9. **Next.** Offer, without forcing: SSH or network access, the SDK installer (`ti-linux-sdk-setup`),
   building your own image (`ti-linux-yocto-build`), or diagnostics (`ti-linux-diagnostic`).

## Troubleshooting

- No output on serial: wrong port or baud, or the boot switches do not select SD. Recheck the
  hardware setup page, and try the other USB-UART ports.
- ROM or bootloader runs and then stops: the image does not match the board variant, or the card was
  not written fully. Re-verify the SHA-256 and rewrite.
- Boots but no login: read the image's release notes on the same TI page for its default account.
- Card not detected on the host: try another reader or port. Never retry a write to an unconfirmed disk.
