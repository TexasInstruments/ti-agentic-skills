# Boot Zephyr on the AM62L EVM

AM62L runs Zephyr on the A53 core and has no on-chip flash to program. Three ways to start it.
Doc page: `getting_started/am62l/flash_hello_world` (SDK 01.00.00.02) or `flash_hello_ti`
(`next`), and `getting_started/am62l/board_setup`
(boot mode switch settings and the board user guide link).

A default build of `am62l_evm/am62l3/a53` produces, in `build/zephyr/`:
`tiboot3.bin` (stage 1: TF-A BL1 + TIFS + board config), `tispl.bin` (stage 2: TF-A BL31 +
Zephyr) and `zephyr.bin`. Run `west blobs fetch hal_ti` once before the first build.

## 1. USB DFU (`west flash`, RAM only)

The board's `west flash` runner is `ti_k3_dfu`: it sends `tiboot3.bin`, waits for the boot ROM
to come back on USB, then sends `tispl.bin`. Nothing is written to storage; the image is gone
after a power cycle.

1. Set the BOOTMODE switches to USB DFU (values in `board_setup`), connect the USB DFU port.
2. Host needs `dfu-util` (`sudo apt install dfu-util`) and permission on the USB device
   (VID:PID `0451:6165`); without a udev rule, run as a user with access or ask the user to add one.
3. Power cycle the board, then `west flash -d build`. If the DFU device is not present the
   runner asks for a power cycle and waits (`--timeout`, default 30 s).

## 2. SD card, direct boot (no U-Boot)

Writes to a removable disk: confirm the device with the user first.

1. Prepare an SD card with a FAT32 boot partition (TI's WIC image linked from `board_setup`
   gives a working layout; writing it with a disk imager erases the card).
2. Ask the user for the mount point of the boot partition, show `lsblk -o NAME,SIZE,MOUNTPOINT,LABEL`
   so they can confirm it is the SD card, then copy:
   ```
   cp build/zephyr/tiboot3.bin build/zephyr/tispl.bin <mount-point>/
   sync
   ```
3. Set BOOTMODE to SD card boot, insert the card, power on.

Boot sequence: boot ROM -> `tiboot3.bin` -> `tispl.bin` (TF-A starts Zephyr at `0x82000000`).

## 3. SD card with U-Boot

1. Copy `build/zephyr/zephyr.bin` to the first FAT partition of an SD card that boots U-Boot
   (the TI WIC image), same confirmation as above.
2. Power on, stop at the U-Boot prompt on the console, then:
   ```
   fatload mmc 1:1 0x82000000 zephyr.bin; dcache flush; icache flush; dcache off; icache off; go 0x82000000
   ```

## Verify

Console is `Main UART 0`, usually `/dev/ttyUSB0`, 115200 8N1. Expected:

```
*** Booting Zephyr OS build <version or commit> ***
Hello World! am62l_evm/am62l3/a53
```

(`Hello TI!` instead of `Hello World!` with `samples/hello_ti` on `next`.) Not verified on an
AM62L board by these skills yet.
