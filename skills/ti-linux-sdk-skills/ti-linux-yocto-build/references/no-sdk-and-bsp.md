# Building without an installed SDK, and choosing the kernel

Evidence: a clone of `oe-layersetup` (`configs/`), a clone of `meta-ti` (branch `wrynose`,
`meta-ti-bsp/conf/machine/include/ti-bsp.inc`, kernel and U-Boot recipes), and the docs "Yocto Layer
Configuration" page. Names and versions change per release: re-read them in the clone you use.

## Pick the configuration file

| Want | Use | Source |
|---|---|---|
| Exactly a published SDK release | `configs/processor-sdk/processor-sdk-<codename>-<release>-config.txt` (pinned commits, plus variants such as `chromium`, `selinux`, `luks`, `nongpu`) | docs "Yocto Layer Configuration" page lists which file builds which machine |
| Newest fixes on a release branch | `configs/arago-<codename>-config.txt` (layers track `HEAD` of the branch) | not reproducible; say so |
| Upcoming or experimental | `arago-<codename>-next-config.txt`, `-wip-config.txt` | unstable |

Default: the pinned `processor-sdk` file for the latest release the docs page lists for the device.
Offer an older release or an `arago-*` branch only when the user asks. List what exists with
`ls configs/processor-sdk | grep <codename>`; the docs page names the file for the device and machine.

## Pick the kernel and bootloader flavour

`TI_PREFERRED_BSP` in `ti-bsp.inc` selects the providers. The file lists the supported values
(in the clone read: `mainline`, `next`, and `ti-7_3`, `ti-6_18`, `ti-6_12`, `ti-6_6`) and its default
(`ti-6_18` there). Set another value in `conf/local.conf` before the build:

```
TI_PREFERRED_BSP = "mainline"
```

- `ti-*`: TI staging kernel and U-Boot (`linux-ti-staging`, `u-boot-ti-staging`), the TI-tested default.
- `mainline`: latest upstream kernel and U-Boot (`linux-ti-mainline`, `u-boot-ti-mainline`), following the
  upstream `master` branch. Some TI-specific features are removed (the clone drops `gc320`), and support
  for a given board is not guaranteed. Check the recipe and the machine's DTS before promising it.
- `next`: upcoming upstream (`linux-ti-next`).
Read `ti-bsp.inc` and the recipes in your own clone for the exact versions; do not quote these.

## Without an SDK

Nothing here needs the SDK installer. Take the machine name from the docs Yocto Layer Configuration
page or `ls meta-ti-bsp/conf/machine` in the clone, and the docs device key from
`ti_processor_sdk_docs_list_variants`. Use `version="latest"` unless the user names a release.
