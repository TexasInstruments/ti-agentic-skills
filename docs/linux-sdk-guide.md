# TI Processor SDK Linux skills: overview, use cases and demo guide

Audience: customers and evaluators of the Linux SDK skills, and TI engineering management, field and applications teams and SDK owners.

Scope: the `ti-linux-sdk-skills` category of this repository and the `ti-processor-sdk-docs` MCP
server. Section 9 states what has and has not been tested. Nothing here is a commitment unless it is
in the catalog ([CATALOG.md](CATALOG.md)).

---

## 1. Summary

A customer clones this repository, runs one setup script and asks an AI coding assistant questions in plain
language ("my board is slow and hot", "load my firmware on the M4", "rebuild U-Boot and put it on an
SD card"). The assistant answers from three sources of truth, not from memory:

1. the customer's installed SDK (`Rules.make`, kernel device trees, boot images, manifest), which the assistant can find, download and verify from ti.com when none is installed,
2. the customer's live board over ssh (read-only checks first),
3. TI's published documentation, searched on demand through the `ti-processor-sdk-docs` MCP server.

This category packages that behavior as **19 skills** plus a **generator** that builds a per-device
fact sheet from the installed SDK. Device facts come from the SDK the customer has, so one set of
skills serves every Sitara/K3 device and release, and nobody hand-maintains per-device tables.

Customer benefit: faster onboarding, answers that match their SoC and SDK release, and an assistant
that says "this SoC has no PRU" instead of inventing a procedure.

TI benefit: one maintained repository, guardrails against hallucinated hardware facts, and a feedback
loop (skills report where docs and SDK disagree).

---

## 2. The problem it solves

```mermaid
flowchart LR
    subgraph Today["Without these skills"]
        A1[New customer installs SDK] --> A2[Reads hundreds of doc pages]
        A2 --> A3[Asks a generic AI assistant]
        A3 --> A4[Answer for the wrong SoC<br/>or an older release]
        A4 --> A5[Bring-up delay,<br/>support ticket]
    end
    subgraph Tomorrow["With these skills"]
        B1[New customer clones the repo] --> B2[setup-linux-sdk.sh installs skills;<br/>fact sheet once an SDK is installed]
        B2 --> B3[Asks the assistant in plain language]
        B3 --> B4[Assistant reads the SDK, the board<br/>and TI docs for that exact device]
        B4 --> B5[Correct commands,<br/>explicit about what it could not verify]
    end
```

Examples of wrong generic answers these skills are written to prevent (found while building them
against the AM62P SDK 12.02):

| A generic assistant says | Reality | How the skills prevent it |
|---|---|---|
| "Load your M4F firmware with remoteproc" | AM62P has no user M4F; its M4F is reserved for security | `ti-linux-remoteproc` reads the device tree first and gates on the cores that exist |
| "Use the `AM625_IOPAD` macro" | Each SoC has its own macro (`AM62PX_IOPAD`, `AM64X_IOPAD`, ...) | `ti-linux-gpio-pinmux` reads the macro from the SDK header |
| "Run the PRU code on PRU0" | AM62P has no PRU-ICSS | `ti-linux-pru` has a gate that stops on SoCs without PRU |
| "Use `k3-respart-tool --config x.yaml`" | The tool is SysConfig-based, no such CLI | `ti-linux-resource-partition` describes only what the SDK ships |
| "tiboot3-gp is the default" | Default depends on the SDK and the security mode | `ti-linux-boot-chain` lists the variants found in the installed SDK |

---

## 3. How it works

### 3.1 Architecture

```mermaid
flowchart TB
    subgraph Host["Customer machine"]
        SDK["Installed SDK<br/>Rules.make, board-support/,<br/>manifest/, bin/, Makefile"]
        REPO["ti-agentic-skills<br/>(this repo, cloned)"]
    end
    REPO -->|setup-linux-sdk.sh, --sdk optional| WS
    SDK -->|read at setup time| GEN["gen-sdk-facts.py"]
    GEN --> KB["Generated fact sheet<br/>.claude/target-platform/&lt;platform&gt;.md + .json"]
    subgraph WS["Workspace"]
        SK[".claude/skills/<br/>19 skills"]
        PR[".claude/target-profile.yaml"]
        KB
        MJ[".mcp.json<br/>registers the docs MCP"]
        ENV["ti-sdk-env.sh (per skill)<br/>exports SOC, PLATFORM, toolchain,<br/>docs device key, KB path"]
    end
    USER((Customer)) -->|plain-language question| LLM["AI assistant<br/>(Claude Code for the one-command setup)"]
    LLM -->|picks by description| SK
    SK --> ENV
    SK --> KB
    LLM -->|read-only first| BOARD[("Live board<br/>ssh")]
    LLM -->|search then read,<br/>device/os/version explicit| MCP[["ti-processor-sdk-docs MCP<br/>local stdio server"]]
    LLM --> SDK
```

### 3.2 Three rules the assistant follows

The skills state these rules, and the shared MCP usage rules
(`shared/ti-linux-sdk-skills/mcp-usage.md`, vendored as `references/mcp-usage.md` into each skill that
calls the docs MCP) spell out the docs-related ones. [trust-and-safety.md](trust-and-safety.md) covers
the safety side.

1. Device values come from the SDK, never from memory.
2. Procedures come from TI docs through the MCP, with device, OS and version passed explicitly.
   If a doc page and the SDK disagree, the SDK wins and both are reported.
3. If something cannot be verified, say so. Ask before any destructive action (flash, partition,
   overwrite boot files).

### 3.3 Why device facts are generated, not written

```mermaid
flowchart LR
    R[New SDK release<br/>or new device] --> I[User runs<br/>setup-linux-sdk.sh<br/>or ti-linux-generate-kb]
    I --> G[gen-sdk-facts.py walks the SDK]
    G --> RM[Rules.make<br/>SOC, PLATFORM, defconfigs, toolchain]
    G --> MF[manifest + board-support dir names<br/>component versions]
    G --> BI[built-images / prebuilt-images<br/>boot files, security variants]
    G --> DT[kernel DTS compiled with cpp+dtc<br/>cores, firmware names, OPPs, GPIO, reserved memory]
    G --> PH[k3-pinctrl.h<br/>IOPAD macro and bit layout]
    RM & MF & BI & DT & PH --> OUT["Fact sheet (md + json)<br/>every line cites its source file"]
```

Maintenance consequence: when TI ships a new SDK or SoC there is **no per-device file to edit** in
this repository. The generator reads whatever that SDK contains. Facts it cannot find are written as
"not found", never guessed. For example, on the AM62L SDK the sheet reports "not found" for
remoteproc nodes and reserved memory because the device tree has none.

### 3.4 What is inside

| Area | Contents |
|---|---|
| `skills/ti-linux-sdk-skills/` | 19 task skills (table in section 4), each self-contained with its own `scripts/`, `references/`, `assets/` |
| `shared/ti-linux-sdk-skills/` | Single source for files vendored into several skills: `ti-sdk-env.sh`, `gen-sdk-facts.py`, `dt-cores.sh`, `build-dtbo.sh`, `sdk-downloads.py`, `target-profile.yaml`, `mcp-usage.md`, `workspace-CLAUDE.md`. Copied by `tools/sync_shared.py`; CI fails on drift |
| `ti-sdk-env.sh` | Reads `Rules.make`; exports SOC, PLATFORM, ARCH, U-Boot machines, DTB prefix, toolchain, docs device key, KB paths |
| `gen-sdk-facts.py` | Builds the fact sheet (stdlib Python, uses `cpp` and `dtc` when available) |
| `setup-linux-sdk.sh` | Installs skills into `<workspace>/.claude/skills` (default `~/ti-linux-workspace`), writes a workspace `CLAUDE.md`, the profile and `.mcp.json`; builds the fact sheet when an SDK is given or found |
| `sdk-downloads.py` | Stdlib downloader vendored into `ti-linux-sdk-setup` and `ti-linux-first-boot`: approved TI hosts only, SHA-256 verified, never overwrites a file |
| `mcp/processor-sdk-docs/` | The documentation MCP server (local stdio, no container, no port) |
| `tools/validate.py` and `tools/sync_shared.py` | CI checks: skill structure, links, name rules, shared-file drift |

---

## 4. The skills

```mermaid
flowchart LR
    QS["ti-linux-sdk-quick-start<br/>entry and router"] --> P0
    subgraph P0["0 First boot"]
        F0[ti-linux-first-boot]
    end
    P0 --> P1
    subgraph P1["1 Setup"]
        S1[ti-linux-sdk-setup]
        S2[ti-linux-generate-kb]
    end
    P1 --> P2
    subgraph P2["2 Customize"]
        C1[ti-linux-gpio-pinmux]
        C2[ti-linux-device-tree-overlay]
        C3[ti-linux-custom-board-port]
        C4[ti-linux-customize-clocks]
        C5[ti-linux-resource-partition]
        C6[ti-linux-yocto-custom-dt]
    end
    P2 --> P3
    subgraph P3["3 Build"]
        B1[ti-linux-build-source]
        B2[ti-linux-yocto-build]
        B3[ti-linux-kernel-module]
    end
    P3 --> P4
    subgraph P4["4 Deploy and run"]
        D1[ti-linux-deploy-image]
        D2[ti-linux-boot-chain]
        D3[ti-linux-serial-console]
        D4[ti-linux-remoteproc]
        D5[ti-linux-pru]
    end
    P4 --> P5
    subgraph P5["5 Validate and debug"]
        V1[ti-linux-diagnostic]
    end
```

| Skill | The customer asks | What the assistant does |
|---|---|---|
| `ti-linux-sdk-quick-start` | "I'm new, where do I start?" | Picks the path from the situation, asks only for the next missing input, writes the profile from supplied answers, routes to the right skill |
| `ti-linux-first-boot` | "Boot my AM62P EVM" | No SDK needed: lists the prebuilt SD images for the device, downloads and verifies one, hands you the `sudo` write command, then guides the boot switches and serial console |
| `ti-linux-sdk-setup` | "Download the SDK", "Is my host ready?" | Finds the latest release and installer on ti.com, downloads and verifies it, then hands you the workspace setup command with `--sdk` filled in; runs the SDK host check, loads environment from `Rules.make`, checks toolchains and MCP |
| `ti-linux-generate-kb` | "What does my SoC have?" | Builds the per-device fact sheet from the SDK |
| `ti-linux-build-source` | "Rebuild kernel and U-Boot" | Discovers the SDK Makefile targets for this SoC and runs them; knows single-stage vs R5+A53 flows |
| `ti-linux-deploy-image` | "Put it on an SD card / eMMC / network boot" | `create-sdcard.sh`, `DESTDIR` installs, eMMC and TFTP/NFS paths; asks before destructive steps |
| `ti-linux-boot-chain` | "No console output", "which tiboot3?" | Boot flow, security modes (GP, HS-FS, HS-SE), verifies boot artifacts |
| `ti-linux-serial-console` | "How do I see the boot log?" | Finds the USB-UART port, connects with screen, minicom, picocom or cu, shows the ROM to SPL to U-Boot to kernel sequence |
| `ti-linux-gpio-pinmux` | "What is this pad? Toggle a GPIO" | Decodes pad registers with the SDK header, lists GPIO chips, safe libgpiod usage |
| `ti-linux-device-tree-overlay` | "Enable PWM without editing the main DT" | Builds an overlay, test-applies it to the SDK DTB, shows how U-Boot loads it |
| `ti-linux-custom-board-port` | "We designed our own board" | Copies the reference board DTS (dry run by default), lists what else references the reference board |
| `ti-linux-remoteproc` | "Run my firmware on the other core" | Lists the cores that exist, their firmware names and state, loads and reads traces; refuses reserved or boot-loaded cores |
| `ti-linux-pru` | "Run PRU code" | Stops on SoCs with no PRU; otherwise the documented load flow |
| `ti-linux-kernel-module` | "Build my driver for the board" | Out-of-tree build against the SDK kernel, warns on vermagic mismatch with the running board |
| `ti-linux-customize-clocks` | "Limit to 800 MHz, save idle power" | cpufreq governors, OPP table from the DTS, LPM latency constraints |
| `ti-linux-resource-partition` | "Give my R5 firmware exclusive DMA channels" | Locates the SysConfig-based tool and its outputs, explains where the QoS header enters U-Boot |
| `ti-linux-yocto-build` | "I need a Yocto image, not the prebuilt rootfs" | `oe-layersetup` flow and `bitbake` targets with host requirements |
| `ti-linux-yocto-custom-dt` | "Get my device tree into the Yocto image" | Where the machine config defines device trees; marks unverified steps as such |
| `ti-linux-diagnostic` | "Board is slow, hot, or behaving oddly" | One read-only JSON snapshot: identity, kernel, memory, thermal, cpufreq, cores, disks, failed units, dmesg errors |

---

## 5. Use cases, end to end

Each use case shows the customer's words and what the assistant does. Evidence quoted below comes
from AM62P EVM (SDK 12.02.00.01.01) and AM62x SDK runs done while the skills were developed, unless
stated otherwise. Section 9 states which scenarios
were run end to end.

### UC1. New customer onboarding ("where do I start?")

```mermaid
sequenceDiagram
    actor C as Customer
    participant A as Assistant
    participant S as ti-linux-sdk-quick-start
    participant E as ti-linux-sdk-setup and ti-linux-generate-kb
    participant M as Docs MCP
    C->>A: I installed the SDK for my EVM. Where do I start?
    A->>S: matches skill by description
    S->>C: asks only for the next missing input (for example the SDK path)
    C->>A: answer
    A->>E: write profile, source ti-sdk-env.sh, run host check, build fact sheet
    E-->>A: SOC, PLATFORM, toolchain, versions, cores, boot files
    A->>M: search "SDK overview getting started" (device, os, version explicit)
    M-->>A: page path, content
    A->>C: Your SDK is X, board is Y, cores are Z. Next: build (UC2) or run an example. Cites doc path.
```

Value: the customer does not have to learn the directory layout or Makefile conventions first.

### UC2. Rebuild kernel, device trees and U-Boot, boot from SD

```mermaid
flowchart TD
    Q["'Rebuild everything from the SDK sources<br/>and boot from my SD card'"] --> BS[ti-linux-build-source]
    BS --> D1["Discover targets from the SDK Makefile<br/>(make -n shows the real chain)"]
    D1 --> K{"SoC flow?"}
    K -->|"K3 with R5 stage"| F1["u-boot-r5, u-boot-a53, linux, linux-dtbs"]
    K -->|"K3 without R5 stage"| F2["a53 only (example: AM62L makerule)"]
    K -->|"Other Sitara families"| F3["single u-boot target, zImage"]
    F1 & F2 & F3 --> DEP[ti-linux-deploy-image]
    DEP --> A{"Which medium?"}
    A -->|SD| SD["create-sdcard.sh (interactive)<br/>or DESTDIR installs"]
    A -->|eMMC| EM["documented boot0 / UDA modes"]
    A -->|network| NW["TFTP + NFS helper scripts"]
    SD & EM & NW --> SEC["Check tiboot3 variant<br/>matches the security mode"]
    SEC --> VER["Verify boot files; boot; run ti-linux-diagnostic"]
```

`make -n u-boot-r5` and `make -n linux` print the real command chain for the installed SDK, and the
assistant tells the user what differs on other SDKs. Destructive steps (SD card write, eMMC write) are
never run silently. Known SDK behavior reported to the user: `make linux` re-applies the default
kernel config each time (a hand-edited `.config` is lost) and also rebuilds U-Boot.

### UC3. "What is this pin and how do I toggle a GPIO?"

Customer pastes `AM62PX_IOPAD(0x01e0, PIN_INPUT_PULLUP, 0)`.

1. `ti-linux-gpio-pinmux` greps the board DTS for the offset: the trailing comment reads `(B25) I2C0_SCL`.
2. It reads the live pad register through debugfs: `00064000`, decoded by the SDK-header-driven
   decoder to `PIN_INPUT_PULLUP`, matching the DTS.
3. It lists GPIO chips on the board with libgpiod and shows named lines.
4. It shows the safe way to toggle a line and warns to check for pad conflicts first.

Value: a correct answer for the customer's SoC macro and board, not a pin table from a different part.

### UC4. Add PWM on the expansion header without touching the main device tree

```mermaid
flowchart LR
    Q["'Use PWM on the RPi header,<br/>no main DT edits'"] --> O[ti-linux-device-tree-overlay]
    O --> L["Find SDK overlay<br/>k3-*-rpi-hdr-ehrpwm.dtso"]
    L --> B["build-dtbo.sh<br/>cpp + dtc -@"]
    B --> T["fdtoverlay test-apply<br/>to the SDK DTB"]
    T --> U["Enable in uEnv.txt<br/>name_overlays"]
    U --> V["Verify on board<br/>device present, no pad conflicts"]
```

On the AM62P SDK the SDK's own `ehrpwm` overlay builds and applies cleanly to the SDK-built board DTB,
and a deliberately broken label fails with `FDT_ERR_NOTFOUND`. The skill also reports that the board
has no runtime configfs overlay interface, so overlays are applied at boot by U-Boot.

### UC5. "Load my M4F firmware" (a trap the assistant must catch)

```mermaid
sequenceDiagram
    actor C as Customer
    participant A as Assistant
    participant R as ti-linux-remoteproc
    participant B as Board
    C->>A: Load my_m4.elf on my AM62P and show its output
    A->>R: dt-cores.sh on the SDK board DTB
    R-->>A: MCU R5F (okay), WKUP R5F (okay), HSM M4F (reserved)
    A->>B: rproc.sh list (read-only)
    B-->>A: remoteproc0 79000000.r5f running, remoteproc1 78000000.r5f attached
    A->>C: This SoC has no user-loadable M4F. The M4F is reserved for security. You can use the MCU R5F: firmware name, location, steps, trace path.
```

Output from the AM62P run:

```
NODE                           COMPATIBLE       FIRMWARE-NAME          STATUS
r5fss@79000000/r5f@79000000    ti,am62-r5f      am62p-mcu-r5f0_0-fw    okay
r5fss@78000000/r5f@78000000    ti,am62-r5f      am62-wkup-r5f0_0-fw    okay
bus@f0000/remoteproc@43c00000  ti,hsm-m4fss     am62p-hsm-m4f-fw       reserved
```

On an AM62x the same question works as asked: the device tree shows an M4F with `am62-mcu-m4f0_0-fw`
and the skill walks the load steps. The skill refuses to touch cores that Linux only attached to (the
device-manager core), and stops cores in a crashed state first.

### UC6. "Run PRU code" (device-dependent answer)

| Device (from its DTS) | `ti-linux-pru` gate result |
|---|---|
| AM62P, AM62A, AM62D, AM62L | Stops: no PRU nodes, tells the user this SoC has no PRU |
| AM62x | Proceeds: 2 PRU cores (`am62x-pru0-fw`, `am62x-pru1-fw`) |
| AM64x | Proceeds: PRU, RTU and TX_PRU cores on two ICSSG instances; warns when an Ethernet driver node owns the same cores |

Caveat: the PRU compiler (`clpru`) is not in the SDK. The skill says where to get it, and no PRU build
was run in the lab.

### UC7. "My board is slow and hot"

```mermaid
flowchart LR
    Q["'Board feels slow and hot'"] --> D[ti-linux-diagnostic]
    D --> SN["ssh bash -s &lt; snapshot.sh<br/>read-only, no tools needed on target"]
    SN --> J["JSON: model, kernel, memory,<br/>thermal zones, cpufreq, cores,<br/>disks, failed units, dmesg errors"]
    J --> I{"Interpret"}
    I -->|"temp high"| T["thermal docs via MCP"]
    I -->|"governor / OPP"| CL[ti-linux-customize-clocks]
    I -->|"core crashed"| RP[ti-linux-remoteproc]
    I -->|"driver errors"| DM["dmesg lines + docs search"]
```

AM62P run (trimmed): model `Texas Instruments AM62P5 SK`, three thermal zones around 52 C, four CPUs
at 1.4 GHz with governor `performance`, remoteproc0 `running`, remoteproc1 `attached`, no failed
units. The script needs no `jq` or `python3` on the target and produces valid JSON on other board
types (also tested on an x86 host).

### UC8. "No console output after I flashed the SD card"

`ti-linux-serial-console`, `ti-linux-boot-chain` and `ti-linux-deploy-image`:

1. Attach the serial console to see where the boot stops (ROM, SPL, U-Boot or kernel).
2. Confirm the `tiboot3` variant on the card matches the silicon security mode (GP, HS-FS, HS-SE);
   the SDK ships several variants and the default differs per SDK.
3. Compare the boot partition files against the SDK images (`verify-boot-artifacts.sh`). On the AM62P
   board all three boot files on the SD card differed from the SDK build, which the tool surfaces.
4. Check the SD speed-mode and bus-width workarounds the docs list for `mmc init failed`.
5. Cite the documentation pages (boot flow, security, migration guide) from the MCP.

Limitation: the skill gives a checklist drawn from the docs. A guided decision tree for "no output"
does not exist yet (section 10).

### UC9. "Limit the CPU to 800 MHz and cut idle power"

`ti-linux-customize-clocks` reads the real OPP table from the SDK DTS for the customer's SoC (OPP
counts and `opp-supported-hw` masks differ per SoC), shows the sysfs commands (governor,
`scaling_max_freq`, `scaling_setspeed`), how to disable an OPP via an overlay node, and the LPM
resume-latency constraint documented by TI. On AM64x, which has no CPU OPP table, it says cpufreq
steps do not apply. It flags a documented unit slip (the docs example uses Hz where sysfs expects kHz).

### UC10. "Give my R5 firmware exclusive resources"

`ti-linux-resource-partition` locates the K3 Resource Partitioning tool in the SDK (SysConfig based),
lists its real inputs and outputs (`.syscfg`, `*_qos.h`), and explains the verified link into the
build: the QoS header is consumed by U-Boot's R5 stage when the QoS option is enabled. It states what
is not documented (how the allocation reaches the device manager firmware) instead of guessing, and
says what to do when the SDK has no tool.

### UC11. "We designed a custom board" (bring-up)

```mermaid
flowchart TD
    Q["'Custom board on this SoC,<br/>different DDR and PHY'"] --> CB[ti-linux-custom-board-port]
    CB --> DR["Dry run: list U-Boot and kernel files<br/>that mention the reference board"]
    DR --> AP["--apply: copy the kernel DTS<br/>(never overwrites)"]
    AP --> PM[ti-linux-gpio-pinmux<br/>pad changes]
    AP --> OV[ti-linux-device-tree-overlay<br/>incremental changes]
    AP --> BD[ti-linux-build-source<br/>rebuild boot stack and DTB]
    BD --> DP[ti-linux-deploy-image]
    DP --> BC[ti-linux-boot-chain<br/>if it does not boot]
    DP --> DG[ti-linux-diagnostic]
    CB -.->|"DDR / PMIC / PHY"| MCP[["Docs MCP: DDR, board bring-up pages"]]
```

The flow is verified at script level. DDR configuration and PMIC changes are pointed to TI
documentation; the repository contains no DDR tuning procedures.

### UC12. "I need a Yocto image for my product"

`ti-linux-yocto-build` gives the documented flow: clone `oe-layersetup`, run the layer setup with the
SDK's config file, source the environment, then `MACHINE=<machine> bitbake -k tisdk-default-image`. It
checks host requirements (disk, swap, packages) with `check-host.sh`, and says which parts could not
be tested. `ti-linux-yocto-custom-dt` explains that a device tree that builds in the SDK flow is not
automatically in the Yocto image, because the machine configuration controls it.

### UC13. "Build my kernel module"

`ti-linux-kernel-module` builds an out-of-tree module against the SDK kernel with the SDK toolchain
(a sample module built as aarch64), refuses an inconsistent environment, and warns when the module's
vermagic will not match the kernel running on the board.

### UC14. Same questions, different SoC

The same skills run unchanged on other devices because every device fact is read from the SDK.

| SoC | Source of the test | Cores found | Pinmux macro found |
|---|---|---|---|
| AM62P | Real SDK 12.02 + live board | MCU R5F, WKUP R5F, HSM M4F (reserved) | `AM62PX_IOPAD` |
| AM62x | Real SDK 12.01 | M4F, WKUP R5F, 2 PRU | `AM62X_IOPAD` |
| AM62L | Real SDK 12.02.00.07.05 (fact sheet generation only, see section 9) | none found | `AM62LX_IOPAD` |
| AM64x | Device tree from the AM62P SDK kernel | M4F, 4 R5F, PRU, RTU, TX_PRU on 2 ICSSG | `AM64X_IOPAD` |
| AM62A | Device tree from the AM62P SDK kernel | R5F x2 (plus a C7x DSP in the generator's JSON) | `AM62AX_IOPAD` |
| AM62D | Device tree from the AM62P SDK kernel | R5F x2 (plus a C7x DSP) | `AM62DX_IOPAD` |

Be precise when presenting: only AM62P (hardware) and AM62x (SDK only) were exercised against real
SDKs with skills. AM62L was run through setup and fact sheet generation. AM64x, AM62A and AM62D were
tested through their device trees only.

### UC15. Documentation questions ("tiboot3 hs-fs vs hs?", "what is the K3 boot flow?")

The assistant searches the MCP with explicit device and version, reads the page, cites the path, and
applies it to the customer's SDK. When the MCP lags the SDK, the skill says so and prefers the SDK's
files. The MCP falls back to the latest published docs when the exact SDK version is not published
(for example AM62L 12.02.00.07.05 falls back to 12.01.00.05.03). Example mismatches the skills already
report: docs name a `gp` tiboot3 that the 12.02 AM62P SDK does not ship; the docs' wake-up R5F memory
pool size differs from the SDK device tree.

---

## 6. Guardrails (why a manager can trust it)

| Risk | Control |
|---|---|
| Hallucinated hardware facts | Facts come from SDK, board and docs only; unverifiable statements are stated as such |
| Wrong device or release | Device key and version are explicit on every docs call; SDK wins over docs; mismatches are reported |
| Destructive actions | Flash, partition and overwrite steps need confirmation; interactive SDK scripts are handed to the user; board checks are read-only first |
| Silent scope creep across devices | A core class (M4F, PRU, DSP) is used only if the device tree has it |
| Stale knowledge | Fact sheet regenerated from the installed SDK; docs fetched live |
| Unsafe skill content | [trust-and-safety.md](trust-and-safety.md) rules, shellcheck in CI, reviewers read every script; private reporting path in [SECURITY.md](../SECURITY.md) |
| Docs server exposure | Local stdio by default, no port; `--http` is opt-in and binds `127.0.0.1`; `..` path segments rejected; asset size capped |
| Maintenance burden | No per-device hand-written tables; CI checks structure, links and shared-file drift |

---

## 7. Maintenance model

```mermaid
flowchart LR
    NR["New SDK release<br/>or new SoC"] --> IN["User runs setup-linux-sdk.sh<br/>or ti-linux-generate-kb"]
    IN --> KB2["Fact sheet regenerated<br/>from the new SDK"]
    NR --> CI["Repo CI<br/>(validate, sync check, shellcheck)"]
    DOC["Docs updated by TI"] --> MCP2["MCP serves new pages"]
    BUG["Customer finds a wrong answer"] --> FIX["Fix skill text or generator<br/>one place, all devices"]
    FIX --> CI
```

A contributor adds a skill by following [skill-spec.md](skill-spec.md) and
[CONTRIBUTING.md](../CONTRIBUTING.md). CI
(`tools/validate.py`) enforces: name equals directory, the category prefix, description up to 1024
characters, `SKILL.md` up to 500 lines, unique names, and no link or script path that leaves the skill
folder. Shared files are edited once under `shared/<category>/` and copied by `tools/sync_shared.py`.
Other SDK teams add their own category with [add-an-sdk-category.md](add-an-sdk-category.md) without
touching existing ones.

---

## 8. Demo script (about 12 minutes)

Setup (before the room): clone the repo, run
`./setup-linux-sdk.sh --workspace ~/demo --sdk <sdk>` (or without `--sdk` to show the download path), open `claude` in `~/demo`, approve the
`ti-processor-sdk-docs` server when prompted, confirm the board is reachable by ssh.

| Min | Say | Show |
|---|---|---|
| 0-1 | "Customer installed the SDK, nothing else." | `ls ~/demo/.claude`, the generated fact sheet header |
| 1-3 | UC1: "I'm new, where do I start?" | Next-missing-input question, environment summary, cited doc path |
| 3-5 | UC5: "Load my M4F firmware on this board." | The assistant corrects the premise from the device tree, offers the R5F |
| 5-6 | UC6: "Run PRU code." | Stops cleanly; contrast with an AM62x workspace if available |
| 6-8 | UC7: "The board feels slow and hot." | Live JSON snapshot, interpretation |
| 8-10 | UC3 or UC4: pin lookup, or PWM overlay build and test-apply | Real decode / overlay output |
| 10-11 | UC2: "Rebuild and put on SD." | Discovered targets, confirmation gate before any write |
| 11-12 | Close | The table in section 9, and the gaps in section 10 |

Questions management will ask, with the honest answers:

- *Does it work on other Sitara parts?* By construction yes, because facts come from each SDK. Tested
  on AM62P (hardware), AM62x (SDK), AM62L (setup and fact sheet), and three more SoCs through device
  trees only.
- *What stops it from making things up?* It reads the SDK or board for device facts, and it states what
  it could not verify. Section 9 lists what is still unproven.
- *Who maintains device data?* Nobody by hand; it is regenerated from each SDK.
- *Does the customer need the internet?* Only for the docs MCP, which runs locally and fetches TI's
  published documentation. Without it the skills fall back to the SDK and say docs were not consulted.

---

## 9. What has been validated, and what has not

"Verified" means run against the real SDK, board or docs. Most skill-level results below were obtained
on AM62P (SDK 12.02.00.01.01) and AM62x (SDK 12.01) during development. They have **not** yet been repeated per skill on the AM62L SDK 12.02.00.07.05 or on
other releases.

| Area | Status |
|---|---|
| Repository checks (`validate.py`, shared-file drift, generated-file freshness, shellcheck, actionlint) | Run in CI on every push |
| Documentation MCP server | Stdio test in CI (tool list, live search and read, path rejection) with pip and uv launchers and via `setup-linux-sdk.sh`; measured about 0.5 s startup and 77 MB idle memory. The FTS5 search path is unexercised because the index is not published for the tested variants (falls back to Sphinx-index scoring). Connection from a real Claude Code session was not yet confirmed end to end |
| `setup-linux-sdk.sh` | Run against the AM62L SDK 12.02.00.07.05: skills installed, profile written, fact sheet generated, `.mcp.json` written. MCP falls back to latest docs because 12.02.00.07.05 is not published |
| Fact sheet generator | AM62P SDK (matches the live board: model, both R5F cores and firmware, seven OPPs), AM62x SDK, AM62L SDK, AM335x and TDA54 SDKs (no crash); more SoCs through device trees |
| `ti-linux-diagnostic` | Run on the AM62P board over ssh; valid JSON; also on an x86 host |
| `ti-linux-remoteproc`, `ti-linux-pru` gating | Run against six SoC device trees and the AM62P board; write paths tested on a fake sysfs tree, not on hardware |
| `ti-linux-gpio-pinmux` | Decoder run on all 206 live pad registers of the AM62P board; GPIO list and read on the board; GPIO write only against stubs |
| `ti-linux-device-tree-overlay` | SDK overlay built and test-applied; not booted on the board |
| `ti-linux-build-source`, `ti-linux-deploy-image` | Targets confirmed with `make -n`; scripts dry-run (eMMC script with `--dry-run` over ssh). No full build, no SD or eMMC write executed |
| `ti-linux-kernel-module` | Sample module built; not loaded on the board |
| `ti-linux-yocto-build`, `ti-linux-yocto-custom-dt` | Commands match TI docs and a local layer clone; no bitbake run; `.bbappend` syntax marked unverified |
| `ti-linux-customize-clocks`, `ti-linux-resource-partition`, `ti-linux-boot-chain` | Facts checked against the SDK DTS, U-Boot source and docs; no change applied to a board |
| `ti-linux-serial-console` | Added in this repository; not exercised against hardware in the lab runs above |
| `ti-linux-first-boot`, SDK discovery and download, the SDK-free `setup-linux-sdk.sh` flow | Offline downloader tests (SHA-256, redirects, retries, cleanup), live AM62P release discovery, and headless Claude Code journeys for each kind of user. No real SD write, boot, full 5 GB download, installer run or install-then-hand-off was executed |
| Fresh-agent natural-language trials | **Partial.** UC3, UC4, UC5, UC6 and a UC2 dry run were executed by an assistant session following the skills against the real SDK and board. The other scenarios were verified at skill, script and documentation level but not run as independent customer sessions |

Next validation step: run the 15 scenarios as independent sessions per target SDK (starting with
AM62L 12.02.00.07.05 and its board), record pass or fail per scenario and skill, fix what fails, and keep
the transcripts as regression tests. Any validated release should then be named in the README and
catalog.

---

## 10. Known gaps

Not implemented today:

| Gap | Note |
|---|---|
| Guided interview with structured prompts and multiple saved target profiles | Quick-start asks plain questions; one profile file |
| Commit batching and message-preview gate, overlay tracker | Not built |
| "Derive carrier" and image promotion skills | Not built. SDK discovery, verified download and first boot from a prebuilt image exist (`ti-linux-sdk-setup`, `ti-linux-first-boot`); SDK install and boot on hardware are not tested end to end |
| Investigator sub-agents (boot, M-core, build) | Can be built on the verified skills |
| Boot-failure decision tree | Only a checklist from the docs today |
| Other Linux variants (Debian, Buildroot, Android, Edge AI) | Prebuilt Debian and Buildroot SD images can be booted with `ti-linux-first-boot`; building or customizing them is not covered |
| Non-K3 families (AM335x, AM437x, AM57x) | Generator and a few skills degrade gracefully; no dedicated coverage |
| One-command setup for agents other than Claude Code | Skills install anywhere the Skills CLI works; MCP registration is manual elsewhere |
| Reproducible evals and regression transcripts | None checked in |
| Real-hardware tests of write paths | GPIO write, firmware load, eMMC write, overlay boot |
| Hosted docs MCP endpoint | Not offered. The server's opt-in `--http` mode exists for a future hosted deployment |

---

## 11. Quick reference for customers

```bash
# one-time
git clone https://github.com/TexasInstruments/ti-agentic-skills
cd ti-agentic-skills
./setup-linux-sdk.sh        # creates ~/ti-linux-workspace; add --sdk <SDK root> if you already have an SDK
cd ~/ti-linux-workspace && claude   # approve the ti-processor-sdk-docs MCP server on first start

# things to say
"I'm new to this SDK, where do I start?"
"Which cores does my SoC have and how do I load firmware on one?"
"Rebuild the kernel and U-Boot and put them on an SD card."
"What does pad 0x1e0 do? Show me the GPIO lines."
"Add PWM on the header with a device tree overlay."
"My board is slow and hot, check it."
"Limit the CPU to 800 MHz."
"I have a custom board based on this EVM."
"I need a Yocto image."
```

### Prompts to try, by kind of user

Once the workspace is set up, say what you want, for example "boot my AM62P EVM", "show the latest Linux SDK for AM64x" or "build a Yocto image with a mainline kernel". The agent finds the device's official images and releases on ti.com, verifies downloads before it uses them.

| If you are | Try saying | What the agent does |
|---|---|---|
| **New to TI Platforms**: a student, hobbyist or first-time board owner | "I just bought an AM62P starter kit. Get it running." | Lists the prebuilt SD card images TI publishes for that device (Yocto, Buildroot, Debian and others) with sizes and SHA-256, and recommends the Yocto default. Asks which board you have, downloads and verifies the image, then gives you the `sudo` command to write the card. It shows the exact disk and waits for your confirmation first. Then guides the boot switches and serial console. |
| **Evaluating** devices or releases, or upgrading from an older SDK | "Compare the latest Linux downloads for AM62P and AM64X." | Reads TI's official download pages and shows every file for each release with size and SHA-256. It does not rank devices from memory and asks about your requirements before recommending. |
| **Open-source Linux or Yocto user**, or a distro integrator | "Build a Yocto image for AM62P with a mainline kernel." | Works without an installed SDK. Checks your host and disk first, uses the pinned `oe-layersetup` configuration for the latest release, and selects the kernel through `TI_PREFERRED_BSP` (TI staging, `mainline` or `next`). It warns that mainline support for a given board is not guaranteed and asks before cloning anything. |
| **TI SDK developer**: kernel and U-Boot builds, device tree, custom boards, remote cores, deployment | "Load firmware on the R5F of my AM62P." or "I have my own carrier board based on AM62P." | Routes to the matching skill. Core lists, boot files and device values come from your SDK and the TI documentation, not from memory. If no SDK is found, it offers to get one. |

Regenerate the device fact sheet after changing SDK sources: ask the assistant to run
`ti-linux-generate-kb`, or from the skill folder run `python3 scripts/gen-sdk-facts.py` (defaults come
from the environment set up by `ti-linux-sdk-setup`).

Install options and agent-specific notes: [install.md](install.md). MCP server details:
[../mcp/processor-sdk-docs/README.md](../mcp/processor-sdk-docs/README.md).
