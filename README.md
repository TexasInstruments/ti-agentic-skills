# TI Agentic Skills

**Bring Texas Instruments development workflows into your AI coding agent.**

TI Agentic Skills is an open, growing collection of [Agent Skills](https://agentskills.io) and [Model Context Protocol](https://modelcontextprotocol.io) (MCP) integrations that help AI agents work more effectively with Texas Instruments (TI) processors, software development kits (SDKs), documentation and development workflows.

Instead of starting every task from scratch, developers can equip their AI agent with TI-specific knowledge and repeatable workflows. This helps developers get started faster, navigate SDKs and documentation, build and customize software, inspect target systems, and troubleshoot common development tasks.

The project starts with **TI Processor SDK Linux for Sitara MPUs** and the **TI Processor SDK Documentation MCP server**. The repository is designed to grow as more TI teams and developers contribute skills for additional platforms and software ecosystems.

- **Repository:** https://github.com/TexasInstruments/ti-agentic-skills
- **Get started (Linux, no SDK needed):** [Set up the Linux SDK environment](#recommended-set-up-the-linux-sdk-environment)
- **Skill catalog:** [docs/CATALOG.md](docs/CATALOG.md)
- **Installation guide:** [docs/install.md](docs/install.md)
- **Linux SDK overview, use cases and demo:** [docs/linux-sdk-guide.md](docs/linux-sdk-guide.md)
- **Contribution guide:** [CONTRIBUTING.md](CONTRIBUTING.md)

---

## What can you do with TI Agentic Skills?

With the relevant skills and MCP tools installed, you can ask a supported AI coding agent to help with practical TI development tasks, for example:

- **Get started with a TI SDK:** locate and inspect an SDK installation, identify the target platform and understand the build environment.
- **Explore TI documentation:** search and retrieve relevant Processor SDK documentation for a selected device, operating system and SDK version.
- **Build and customize software:** work through Linux kernel, U-Boot, Yocto and device-tree workflows.
- **Bring up and configure a board:** investigate boot components, serial-console output, GPIO, pin multiplexing, device-tree overlays and remote processors.
- **Develop for custom hardware:** use supported workflows to adapt a TI reference platform for a custom board.
- **Diagnose a running target:** collect system information and inspect common platform and runtime health indicators.
- **Understand platform-specific details:** use TI SDK documentation and skill guidance as context while planning or carrying out development tasks.

The agent provides assistance; developers remain responsible for reviewing generated commands and code, validating changes on their hardware, and making engineering decisions.

## What is available today?

The initial release includes the following components.

| Component | What it provides | Availability |
|---|---|---|
| TI Linux SDK Agent Skills for Sitara MPUs | A collection of focused workflows for Processor SDK Linux development, from SDK setup and builds to board customization, deployment and diagnostics. | Available |
| TI Processor SDK Documentation MCP | An MCP server that lets an AI agent discover supported documentation variants, search TI Processor SDK documentation, read pages and retrieve related assets. | Available |
| TI Zephyr SDK Documentation MCP | An MCP server that searches and reads the TI Zephyr SDK docs (MSPM0, MSPM33, AM13, AM62L) and the Zephyr project docs, and looks up Kconfig options and C API declarations. See [mcp/zephyr-sdk-docs](mcp/zephyr-sdk-docs/README.md). | Preview |
| TI Zephyr SDK Agent Skills for MSPM0, MSPM33, AM13 and AM62L | Workflows for the TI Zephyr SDK, from SDK setup and new applications to Kconfig, devicetree, building, flashing, the serial console and twister. | Preview |
| Additional TI platform and software skills | New skill categories contributed by TI teams and the developer community. | Planned / evolving |

### 1. Linux SDK Agent Skills

The first skill category is `ti-linux-sdk-skills`, focused on TI Processor SDK Linux for Sitara MPUs.

The current catalog includes skills for:

- SDK quick start and SDK environment setup
- Linux kernel, device tree and U-Boot builds
- Yocto / Arago build workflows and device-tree customization
- Boot-chain inspection and serial-console access
- Custom-board porting and device-tree overlays
- GPIO and pin multiplexing
- Kernel modules
- Remote processors, PRU and resource partitioning
- Image deployment, clock customization and diagnostics
- Generating a platform knowledge base

See the [complete Linux SDK skill catalog](docs/CATALOG.md) for individual skill names and descriptions. The catalog is the source of truth for the skills currently published in this repository.

### 2. TI Processor SDK Documentation MCP

The `ti-processor-sdk-docs` MCP server gives compatible AI agents a structured way to access TI Processor SDK documentation.

Its tools allow an agent to:

- List supported device and operating-system documentation variants.
- List SDK documentation versions published on TI websites.
- Search documentation using a query and selected device, OS and version.
- Read a documentation page as clean text.
- Discover images and diagrams associated with a page.
- Retrieve an individual documentation asset.

The server currently supports documentation sources described in its own guide, including versioned Processor SDK documentation and the latest GitHub documentation source.

See [Processor SDK docs MCP documentation](mcp/processor-sdk-docs/README.md) for supported tools, configuration, environment variables and requirements.

### 3. Zephyr SDK Agent Skills

The `ti-zephyr-sdk-skills` category covers the TI Zephyr SDK on MSPM0, MSPM33, AM13 and AM62L, installed from ti.com or cloned from GitHub as a west workspace.

The current catalog includes skills for:

- SDK quick start and workspace setup
- Creating an application outside the SDK
- Kconfig options and devicetree / pinctrl overlays
- Building, flashing (by probe serial when several boards are connected) and the serial console
- Running twister build-only or on hardware
- Generating a per-board knowledge base from a real build

These skills need no MCP server: they read the docs shipped in the SDK or the published ti-zephyr docs. The category is a preview until all four families are verified on hardware; see the [catalog](docs/CATALOG.md) for its status.

---

## Get started

### Recommended: Set up the Linux SDK environment

For developers using TI Processor SDK Linux with Claude Code, the repository provides a setup script that installs the Linux SDK skills and configures the documentation MCP integration in a workspace. No SDK, TI account or board experience is needed to start.

```bash
git clone https://github.com/TexasInstruments/ti-agentic-skills.git
cd ti-agentic-skills

./setup-linux-sdk.sh                  # creates ~/ti-linux-workspace (--workspace <dir> to change)

cd ~/ti-linux-workspace
claude
```

Then say what you want to the agent. The prompts that work well depend on who you are: a first-time board owner, someone evaluating devices, an open-source Linux or Yocto user, or a TI SDK developer. See [Prompts to try, by kind of user](docs/linux-sdk-guide.md#prompts-to-try-by-kind-of-user) for example prompts and what the agent does for each.

`--sdk` is optional. Start in any workspace and work with the skills straight away; an installed SDK is only needed for tasks that use its sources, such as kernel or U-Boot builds.

- **No SDK installed:** run `./setup-linux-sdk.sh` ("no SDK found" is expected) and start `claude`. When a task needs the SDK, the agent shows the latest release and its installer from ti.com, downloads and verifies it, and walks you through the installation. It finishes by giving you the same setup command with `--force --sdk <installed SDK>` filled in; paste it and restart `claude`.
- **SDK already installed:** pass its directory, the one that contains `Rules.make`. If you have only the downloaded `.bin` installer, run it first, or let the agent do it.

  ```bash
  ./setup-linux-sdk.sh --workspace ~/my-ti-workspace --sdk /path/to/ti-processor-sdk-linux
  ```

`--workspace` picks another directory. `--force` replaces the workspace skills, profile and `.mcp.json`, so local edits there are lost.

The setup script prepares the workspace with:

- Linux SDK skills under `.claude/skills/`
- A `CLAUDE.md` that routes TI Linux requests to those skills and holds the command to re-run after an SDK install
- A target profile, containing the SDK location when `--sdk` is given
- A generated target-platform knowledge base, when an SDK path is available
- MCP configuration for the TI Processor SDK Documentation server

Claude Code will ask you to approve the project MCP server when it is first used in the workspace.

**Note:** This one-command setup is currently designed for Claude Code. For other agents, install skills using the Skills CLI and configure the MCP server using the MCP configuration mechanism supported by your agent, see [docs/install.md](docs/install.md).

### Set up the Zephyr SDK environment

Install the TI Zephyr SDK for your device from ti.com (for example into `~/ti/mspm0_zephyr_sdk_01_00_00_02`) and run its `setup_env.sh` once. Then:

```bash
./setup-zephyr-sdk.sh \
  --workspace ~/my-zephyr-workspace \
  --sdk ~/ti/mspm0_zephyr_sdk_01_00_00_02 \
  --board lp_mspm0g3507

cd ~/my-zephyr-workspace
claude
```

The script installs the Zephyr SDK skills under `.claude/skills/`, writes a target profile with the SDK and board, and generates the board knowledge base under `.claude/ti-zephyr-facts/` (one build of the TI hello sample). `--sdk` also accepts a west workspace cloned from GitHub; without `--board` the knowledge base is skipped. A rerun keeps installed skills and the profile, including your edits; `--force` replaces them. Ask the agent to get started with the TI Zephyr SDK.

### Install individual skills or browse the catalog

You can install selected skills without running the full setup:

```bash
# List skills available in this repository
npx skills add TexasInstruments/ti-agentic-skills --list

# Install one skill into Claude Code
npx skills add TexasInstruments/ti-agentic-skills \
  --skill ti-linux-sdk-setup \
  -a claude-code

# Install multiple skills
npx skills add TexasInstruments/ti-agentic-skills \
  --skill ti-linux-sdk-setup \
  --skill ti-linux-build-source \
  -a claude-code
```

Replace the skill names with those listed in [docs/CATALOG.md](docs/CATALOG.md).

The Skills CLI supports multiple coding-agent targets. Select the agent you use and consult the CLI documentation for the current list of supported agents and installation options. For Claude Code, specify `-a claude-code` so the skills are installed in a location Claude Code recognizes.

### Install as a Claude Code plugin

```text
/plugin marketplace add TexasInstruments/ti-agentic-skills
/plugin install ti-linux-sdk-skills --marketplace TexasInstruments/ti-agentic-skills
```

The marketplace has one plugin per category. This installs the skills. To add the documentation MCP,
use the setup script above or follow [docs/install.md](docs/install.md).

### Install from a local checkout

If you have cloned this repository, you can list and install skills using the repository installer:

```bash
# List available skills
./tools/install.sh --list

# Install the complete Linux SDK skill category
./tools/install.sh --category ti-linux-sdk-skills

# Install selected skills
./tools/install.sh \
  --skill ti-linux-sdk-setup \
  --skill ti-linux-diagnostic
```

The local installer copies skills. It does not configure the MCP server, target profile or knowledge base. Use `setup-linux-sdk.sh` for the complete Claude Code workspace setup.

For additional installation options and agent-specific instructions, see [docs/install.md](docs/install.md).

---

## What is coming next?

This repository is intended to become a growing collection of TI agentic development capabilities, not a one-time release.

The initial focus is Linux SDK development. Over time, we expect to expand coverage across more TI devices, SDKs, software stacks and developer workflows. Potential areas for future contributions include:

- Additional TI processor and MCU SDKs
- RTOS development and configuration workflows
- Connectivity software and wireless development
- Edge AI and embedded machine-learning workflows
- Hardware bring-up, peripheral configuration and debugging
- Application development, system integration and deployment
- Additional documentation MCP servers and tool integrations

These are areas of interest, not release commitments. Availability will be reflected in the repository's skill catalog and release notes as capabilities are contributed, reviewed and published.

**Check the catalog regularly** for the latest available skills. Only items explicitly marked as available in the catalog should be considered released.

---

## Build and contribute a new skill

TI Agentic Skills is intended to grow through collaboration. Developers who understand a TI device, SDK, software component or development workflow are encouraged to contribute.

A good skill captures a repeatable task that a developer would otherwise need to research, remember or perform manually. It should give an AI agent clear instructions, the right context, and where useful scripts or reference material to complete that task safely and consistently.

### What makes a good skill?

A useful contribution should:

- Solve a clearly defined developer problem or workflow.
- Be specific about the TI device, SDK, software component and supported versions.
- Explain when the skill should be used and what information it needs from the developer.
- Provide accurate, actionable steps and expected outcomes.
- Include scripts or reference material only when they add value.
- Handle missing prerequisites and unsupported configurations gracefully.
- Avoid destructive actions unless they are clearly explained and require appropriate user confirmation.
- Be tested with a real AI agent and, where applicable, the actual SDK, tools or hardware.

### Contribution workflow

1. **Identify a use case.** Start with a recurring task, developer pain point or gap in the current catalog. Check existing skills and open issues to avoid duplication.
2. **Discuss the proposal.** Open a GitHub issue describing the target device or SDK, the problem, the intended workflow and the expected benefit. This helps align on scope and ownership before substantial implementation.
3. **Create the skill.** Fork the repository and create the skill under the appropriate category:
   `skills/<category>/<skill-name>/`
4. **Use the template.** Start with `template/skill-template/SKILL.md` and follow the [skill specification](docs/skill-spec.md). A skill can include its own `scripts/`, `references/` and `assets/` directories.
5. **Keep it self-contained.** A skill should work when installed on its own. Keep its links and script paths within the skill folder; do not rely on undeclared files elsewhere in the repository.
6. **Validate and test.** Run the repository checks and test the skill with a real agent against the relevant SDK, tool or hardware. Do not include commands or procedures that have not been verified.
7. **Submit a pull request.** Explain the use case, supported platforms and versions, test environment, validation performed and any limitations. Follow the repository's Developer Certificate of Origin sign-off requirement.

For a new SDK or software category, follow [Add an SDK category](docs/add-an-sdk-category.md) as well as the contribution guide.

### Local validation

Before submitting a pull request, run:

```bash
python3 tools/sync_shared.py
python3 tools/build.py
python3 tools/validate.py
```

Sign off commits using:

```bash
git commit -s
```

Then open a pull request against this repository. The repository's CI checks and designated code owners will review the contribution.

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the complete rules and review process.

---

## Collaborate with us

This project follows the [Contributor Covenant 2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/). Report conduct concerns privately to the repository maintainers, using a GitHub private security advisory on this repository, not a public issue.

There are several ways to participate:

- **Use the skills:** Try them in your development workflow and share feedback on what works and what is missing.
- **Report issues:** Open a GitHub issue for incorrect guidance, missing coverage, documentation gaps or installation problems. Include the device, SDK version, agent and relevant logs, while removing confidential information. For security vulnerabilities, malicious or unsafe skill content, or exposed secrets, do not open an issue: see [Security and responsible use](#security-and-responsible-use).
- **Suggest a skill:** Propose a workflow that would help other TI developers or customers.
- **Contribute:** Submit a pull request with a new skill, an improvement, a test or documentation.
- **Help maintain a category:** Work with the relevant maintainers to review issues, keep skills current and validate changes as SDKs evolve.

Start here: [GitHub Issues](https://github.com/TexasInstruments/ti-agentic-skills/issues) · [Pull Requests](https://github.com/TexasInstruments/ti-agentic-skills/pulls) · [Contributing Guide](CONTRIBUTING.md)

---

## Repository structure

```text
ti-agentic-skills/
├── skills/       Agent Skills, organized by SDK or software category
├── mcp/          MCP servers and integrations used by skills
├── shared/       Shared source material distributed into skills
├── registry/     Category metadata and configuration
├── tools/        Build, validation, synchronization and installation tools
├── docs/         Installation guides, specifications and skill catalog
└── template/     Starter template for new skills
```

The repository is organized by category so that teams can contribute and maintain skills for different TI platforms and software ecosystems without coupling unrelated workflows.

---

## Compatibility and requirements

- Skills use the open [Agent Skills specification](https://agentskills.io/specification).
- Skills can be installed into compatible coding agents using the Skills CLI. Actual support depends on the agent and its implementation of the Agent Skills format.
- MCP integrations require an agent that supports MCP and must be configured for that agent.
- The full `setup-linux-sdk.sh` and `setup-zephyr-sdk.sh` workflows currently target Claude Code.
- The Zephyr SDK skills need Linux, the SDK's Python venv (Python 3.12 or newer) and, for a west workspace cloned from GitHub, a TI OpenOCD build for AM13 and MSPM33.
- The Processor SDK Documentation MCP requires Python 3.10 or newer and internet access to the TI documentation source described in its guide.

See [Installation](docs/install.md) for current setup details and limitations.

---

## Security and responsible use

Agent skills provide instructions and may include executable scripts. They operate with the permissions of the AI agent and environment in which they run.

Before installing or using a skill:

- Review its instructions, scripts and dependencies.
- Understand what commands it may run and what files or systems it may access.
- Review proposed changes before applying them.
- Back up important data and use appropriate development or test environments.
- Validate generated code, configuration and commands on your target hardware.

Do not provide secrets, credentials, proprietary source code or customer data to an AI agent unless your organization's policies and the tools you use explicitly permit it.

**Reporting a vulnerability:** report security vulnerabilities, malicious or unsafe skill content and exposed secrets privately, using GitHub private vulnerability reporting on the repository's Security tab or TI product security at [ti.com/security](https://www.ti.com/security). Do not open a public issue. See [SECURITY.md](SECURITY.md).

See [docs/trust-and-safety.md](docs/trust-and-safety.md) for the rules every skill must follow.

---

## License

This repository is distributed under the [BSD 3-Clause License](LICENSE), subject to the terms in the license file. Individual components may have additional notices or requirements; review the relevant files before use or redistribution.

---

## Be part of the journey

We are building an open, collaborative ecosystem that brings TI knowledge and development workflows closer to the AI tools developers use every day.

Start with Linux SDK skills today. Explore, build, share feedback and help shape what comes next.

**Explore the repository: https://github.com/TexasInstruments/ti-agentic-skills**
