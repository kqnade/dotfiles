#!/usr/bin/env python3
"""Behavior tests for the managed T3 Code telemetry endpoints."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
ENDPOINTS = {
    "otlpTracesUrl": "http://127.0.0.1:4318/v1/traces",
    "otlpMetricsUrl": "http://127.0.0.1:4318/v1/metrics",
    "otlpLogsUrl": "http://127.0.0.1:4318/v1/logs",
}


class T3SettingsTests(unittest.TestCase):
    def apply(self, home: Path, os_name: str) -> subprocess.CompletedProcess[str]:
        platform = {"os": os_name, "kernel": {"osrelease": os_name}}
        return subprocess.run(
            [
                "chezmoi",
                "--source", str(ROOT),
                "--destination", str(home),
                "--override-data", json.dumps({"chezmoi": platform}),
                "--persistent-state", str(home / "state.boltdb"),
                "--no-tty",
                "apply", str(home / ".t3"),
            ],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_macos_points_t3_at_the_local_collector_and_keeps_user_settings(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            target = home / ".t3/userdata/settings.json"
            target.parent.mkdir(parents=True, mode=0o700)
            target.write_text(
                json.dumps(
                    {
                        "ghqCloneLayout": True,
                        "observability": {
                            "otlpTracesUrl": "https://example.invalid/v1/traces",
                            "futureSetting": "kept",
                        },
                    }
                )
            )
            target.chmod(0o600)

            for _ in range(2):
                result = self.apply(home, "darwin")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    json.loads(target.read_text()),
                    {
                        "ghqCloneLayout": True,
                        "observability": {"futureSetting": "kept", **ENDPOINTS},
                    },
                )
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            self.assertEqual(target.parent.stat().st_mode & 0o777, 0o700)

    def test_macos_creates_the_endpoints_before_t3_first_runs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            result = self.apply(home, "darwin")

            self.assertEqual(result.returncode, 0, result.stderr)
            settings = home / ".t3/userdata/settings.json"
            self.assertEqual(json.loads(settings.read_text()), {"observability": ENDPOINTS})

    def test_linux_leaves_t3_state_alone(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [
                    "chezmoi",
                    "--source", str(ROOT),
                    "--destination", directory,
                    "--override-data",
                    json.dumps({"chezmoi": {"os": "linux", "kernel": {"osrelease": "linux"}}}),
                    "--persistent-state", str(Path(directory) / "state.boltdb"),
                    "managed",
                ],
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        managed = result.stdout.splitlines()
        self.assertTrue(managed)
        self.assertFalse([path for path in managed if path.split("/")[0] == ".t3"])


if __name__ == "__main__":
    unittest.main()
