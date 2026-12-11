#!/usr/bin/env python3
"""Behavior tests for the Claude secret-scanning PreToolUse hook."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "dot_claude/hooks/executable_scan-secrets.sh"


class ScanSecretsTests(unittest.TestCase):
    def run_hook(self, payload: dict, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["/bin/bash", str(HOOK)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )

    def decision(self, result: subprocess.CompletedProcess[str]) -> dict:
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["hookSpecificOutput"]

    def test_missing_jq_denies_the_write(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            env = os.environ.copy()
            env["PATH"] = directory
            result = self.run_hook(
                {"tool_name": "Write", "tool_input": {"content": "plain text"}},
                env=env,
            )
        output = self.decision(result)
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertIn("jq", output["permissionDecisionReason"])

    def test_secret_content_requires_confirmation(self) -> None:
        for content in (
            "AIza" + "A" * 35,
            "npm_" + "a" * 36,
            "glpat-" + "a" * 20,
            "-----BEGIN ENCRYPTED PRIVATE KEY-----",
            "-----BEGIN PRIVATE KEY-----",
        ):
            with self.subTest(content=content):
                result = self.run_hook({
                    "tool_name": "Write",
                    "tool_input": {"file_path": "secret.txt", "content": content},
                })
                output = self.decision(result)
                self.assertEqual(output["permissionDecision"], "ask")
                self.assertEqual(output["hookEventName"], "PreToolUse")


if __name__ == "__main__":
    unittest.main()
