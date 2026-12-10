# Build OpenOCD for AM13 and MSPM33 (west workspace from GitHub only)

Only needed when the workspace was cloned from GitHub. The SDK installer already ships this
OpenOCD in `<sdk-install-dir>/toolchain`. The stock OpenOCD of the Zephyr SDK toolchain has no
AM13 or MSPM33 support.

Source: `https://github.com/TexasInstruments/ti-openocd`, branch `ti-zephyr` (also used by the
SDK installer). It supports AM13, MSPM33 and MSPM0.

## Steps

1. Build dependencies (needs sudo; ask the user to run it):
   ```
   sudo apt install libusb-1.0-0-dev libhidapi-dev libtool autoconf automake pkg-config texinfo
   ```
2. Get the sources, next to the workspace:
   ```
   git clone -b ti-zephyr https://github.com/TexasInstruments/ti-openocd ~/zephyrproject/openocd
   cd ~/zephyrproject/openocd
   git submodule update --init jimtcl
   ```
   Only the `jimtcl` submodule is needed with `--enable-internal-jimtcl`. Skipping the others
   avoids fetching `libjaylink`, which some proxies block.
3. Configure and build:
   ```
   ./bootstrap
   ./configure --prefix=/usr/local --enable-internal-jimtcl --enable-xds110 --enable-cmsis-dap --disable-jlink
   make -j"$(nproc)"
   ```
4. Install, with confirmation first (writes to `/usr/local`):
   ```
   sudo make install
   ```
   Without sudo, install into the home directory instead and point the flash skill at it:
   `./configure --prefix="$HOME/.local" ...`, `make install`, `export TI_OPENOCD=$HOME/.local/bin/openocd`.

## Verify

- `/usr/local/bin/openocd --version` prints a version line.
- `ls /usr/local/share/openocd/scripts/board/ti/` lists `am13e230x-launchpad.cfg` and `lp_mspm33.cfg`.
- With the board connected, this attaches and exits without flashing anything:
  ```
  /usr/local/bin/openocd -s /usr/local/share/openocd/scripts -f board/ti/lp_mspm33.cfg -c "init; shutdown"
  ```
  (AM13: `-f board/ti/am13e230x-launchpad.cfg`.) Expect `Cortex-M33 ... processor detected`.

## Why west still needs flags

Installing OpenOCD on `PATH` is not enough: the Zephyr SDK toolchain adds its own host tools to
CMake's search path ahead of `PATH`, so the build records the stock OpenOCD in
`build/zephyr/runners.yaml`. Check with:

```
grep -A1 '^  openocd:' build/zephyr/runners.yaml
```

Pass the TI one explicitly (the flash script does this for a cloned workspace):

```
west flash --openocd /usr/local/bin/openocd --openocd-search /usr/local/share/openocd/scripts
```

Twister on hardware takes the same flags:
`--west-flash="--openocd=/usr/local/bin/openocd,--openocd-search=/usr/local/share/openocd/scripts"`.
