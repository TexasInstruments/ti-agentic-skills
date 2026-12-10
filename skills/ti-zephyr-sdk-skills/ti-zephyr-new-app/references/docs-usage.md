# Where the TI Zephyr SDK documentation comes from

Skills do not copy TI documentation. They point to it and read it when needed.

## Sources, in order

1. **The user's own tree.** The `.rst` sources are in `<workspace>/ti-zephyr/doc/`, and an
   installer SDK also has the built HTML in `<sdk-install-dir>/docs/ti-zephyr/<family>/`
   (`$TI_ZEPHYR_DOCS`). These match the installed version, so prefer them.
2. **The published docs** for the family (`$TI_ZEPHYR_DOCS_URL`):
   `https://texasinstruments.github.io/ti-zephyr/docs/ti-zephyr/<family>/`, with `<family>` one of
   `mspm0`, `mspm33`, `am13`, `am62l`. Built from the `next` branch of
   `https://github.com/TexasInstruments/ti-zephyr`, so they can be newer than the installed SDK.
3. **Upstream Zephyr** for generic topics (west, Kconfig, devicetree, twister, runners):
   `https://docs.zephyrproject.org/latest/`. Prefer the docs of the Zephyr version in
   `$TI_ZEPHYR_BASE_VER` when the behavior changed between releases.

## Useful pages (relative to the `doc/` folder or the published family root)

| Topic | Page |
|---|---|
| Install the SDK | `getting_started/<family>/download_install_setup` |
| Connect the board | `getting_started/<family>/board_setup` |
| Build the hello sample | `getting_started/<family>/build_hello_world` (SDK 01.00.00.02) or `build_hello_ti` (`next`) |
| Flash and verify | `getting_started/<family>/flash_hello_world` or `flash_hello_ti` |
| Workspace from GitHub (no installer) | `getting_started/<family>/developer_setup_guide` |
| Boards and features | `board_support/<family>/index` |
| Drivers, libraries, services | `components/...` |

## Released SDK and `next` differ

The published docs follow `next`; the installer follows its release. Known difference:
the TI hello sample is `ti-zephyr/samples/hello_world` (prints `Hello World! <board>`) in SDK
01.00.00.02 and `ti-zephyr/samples/hello_ti` (prints `Hello TI! <board>`) on `next`. Check the
user's tree (`ls "$TI_ZEPHYR_ROOT/ti-zephyr/samples"`) before naming a sample or a page.

## Rules

1. Read the page before giving a procedure. Do not answer from memory.
2. Cite the path or URL you used.
3. The workspace on disk is the authority for values (board names, Kconfig options, devicetree
   nodes). If the docs and the tree disagree, report both.
4. If a page names another SoC family or version than the user's, say which parts came from it.
