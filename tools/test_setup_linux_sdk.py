#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Texas Instruments Incorporated
"""Check Linux setup with and without an SDK; no network required."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "setup-linux-sdk.sh"


class SetupTest(unittest.TestCase):
    def test_workspace_and_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "new-workspace"
            sdk = root / "sdk"
            sdk.mkdir()
            (sdk / "Rules.make").write_text("# test SDK\n")
            env = {**os.environ, "TI_SDK_ROOT": "", "PROCESSOR_SDK_LINUX": ""}

            def run(*args):
                return subprocess.run([str(SETUP), "--workspace", str(workspace), "--no-mcp", "--no-kb", *args],
                                      env=env, capture_output=True, text=True, check=True)

            first = run()
            self.assertIn("no SDK found", first.stdout)
            installed = workspace / ".claude/skills/ti-linux-sdk-setup"
            self.assertTrue((installed / "scripts/sdk-downloads.py").is_file())
            claude_md = (workspace / "CLAUDE.md").read_text()
            self.assertIn("ti-linux-sdk-quick-start", claude_md)
            self.assertIn(f"{SETUP} --workspace {workspace} --force", claude_md)
            skill = installed / "SKILL.md"
            profile = workspace / ".claude/target-profile.yaml"
            skill.write_text("customer edits\n")
            run("--sdk", str(sdk))
            self.assertEqual(skill.read_text(), "customer edits\n")
            self.assertNotIn(str(sdk), profile.read_text())
            run("--sdk", str(sdk), "--force")  # the command the agent hands over after an install
            self.assertNotEqual(skill.read_text(), "customer edits\n")
            self.assertIn(str(sdk), profile.read_text())


if __name__ == "__main__":
    unittest.main()
