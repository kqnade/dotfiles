#!/usr/bin/env python3
"""Behavior tests for the collector service wrapper and its secret handling."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from client_runtime_fixture import ROOT, deploy_client_runtime


SERVE = ROOT / "scripts/otelcol-serve.sh"
REFERENCE = "op://Tests/New Relic/credential"


class OtelcolServeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.log = self.home / "commands.log"
        self.config = self.home / ".config/otelcol/config.yaml"
        self.config.parent.mkdir(parents=True)
        self.config.write_text("receivers: {}\n")
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        collector = bin_dir / "otelcol-contrib"
        scripts = {
            "mise": (
                'case "$*" in\n'
                f'  *"which otelcol-contrib") printf "%s\\n" "{collector}" ;;\n'
                f'  *"which op") printf "%s\\n" "{bin_dir / "op"}" ;;\n'
                '  *) exit 1 ;;\n'
                "esac\n"
            ),
            "op": (
                'printf "op %s\\n" "$*" >>"$COMMAND_LOG"\n'
                'printf "%s\\n" "${OP_KEY:-}"\n'
                'exit "${OP_STATUS:-0}"\n'
            ),
            "otelcol-contrib": (
                'printf "collector %s key=%s\\n" "$*" "$NEW_RELIC_LICENSE_KEY" >>"$COMMAND_LOG"\n'
            ),
        }
        for name, script in scripts.items():
            path = bin_dir / name
            path.write_text("#!/bin/sh\n" + script)
            path.chmod(0o755)
        self.environment = {
            "HOME": str(self.home),
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "COMMAND_LOG": str(self.log),
            "OTELCOL_WAIT_ATTEMPTS": "2",
            "OTELCOL_WAIT_INTERVAL_SECONDS": "0",
        }

    def serve(self, reference: str, **environment: str) -> subprocess.CompletedProcess[str]:
        deploy_client_runtime(
            self.home,
            {"client_runtime": {"onepassword": {"references": {"new_relic": reference}}}},
        )
        return subprocess.run(
            ["bash", str(SERVE)],
            cwd=ROOT,
            env={**self.environment, **environment},
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    def commands(self) -> list[str]:
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_collector_receives_the_key_only_through_its_environment(self) -> None:
        result = self.serve(REFERENCE, OP_KEY="license-key")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.commands(),
            [
                f"op read {REFERENCE}",
                f"collector --config=file:{self.config} key=license-key",
            ],
        )

    def test_unreadable_key_exits_without_starting_the_collector(self) -> None:
        result = self.serve(REFERENCE, OP_STATUS="1")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.commands(), [f"op read {REFERENCE}"] * 2)
        self.assertIn("not ready within 2 attempts", result.stderr)

    def test_empty_key_does_not_start_the_collector(self) -> None:
        result = self.serve(REFERENCE, OP_KEY=" ")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.commands(), [f"op read {REFERENCE}"] * 2)
        self.assertIn("license key is empty", result.stderr)

    def test_invalid_reference_fails_before_reading_1password(self) -> None:
        result = self.serve("Personal/New Relic")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.commands(), [])
        self.assertIn("reference is missing or invalid", result.stderr)


if __name__ == "__main__":
    unittest.main()
