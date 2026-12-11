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
KEY = "license-key"


class OtelcolServeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.argv = self.home / "collector.argv"
        self.key = self.home / "collector.key"
        config = self.home / ".config/otelcol/config.yaml"
        config.parent.mkdir(parents=True)
        config.write_text("receivers: {}\n")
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
            "op": 'printf "%s\\n" "$OP_KEY"\n',
            "otelcol-contrib": (
                'printf "%s\\n" "$@" >"$COLLECTOR_ARGV"\n'
                'printf "%s" "$NEW_RELIC_LICENSE_KEY" >"$COLLECTOR_KEY"\n'
            ),
        }
        for name, script in scripts.items():
            path = bin_dir / name
            path.write_text("#!/bin/sh\n" + script)
            path.chmod(0o755)
        self.environment = {
            "HOME": str(self.home),
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "OP_KEY": KEY,
            "COLLECTOR_ARGV": str(self.argv),
            "COLLECTOR_KEY": str(self.key),
            "OTELCOL_WAIT_ATTEMPTS": "2",
            "OTELCOL_WAIT_INTERVAL_SECONDS": "0",
        }

    def test_collector_receives_the_key_only_through_its_environment(self) -> None:
        deploy_client_runtime(
            self.home,
            {"client_runtime": {"onepassword": {"references": {"new_relic": REFERENCE}}}},
        )
        result = subprocess.run(
            ["bash", str(SERVE)],
            cwd=ROOT,
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(KEY, self.argv.read_text())
        self.assertEqual(self.key.read_text(), KEY)


if __name__ == "__main__":
    unittest.main()
