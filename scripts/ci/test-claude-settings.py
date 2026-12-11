#!/usr/bin/env python3

"""Check that managed Claude settings keep their hooks and telemetry destination."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ClaudeSettingsTests(unittest.TestCase):
    def settings_for(self, os_name: str) -> dict:
        result = subprocess.run(
            [
                "chezmoi",
                "--source",
                str(ROOT),
                "--override-data",
                json.dumps({"chezmoi": {"os": os_name}}),
                "execute-template",
                "--file",
                str(ROOT / ".chezmoitemplates/claude-settings.json.tmpl"),
            ],
            text=True,
            capture_output=True,
            check=True,
        )
        return json.loads(result.stdout)

    def test_macos_apply_drops_extra_hooks_and_preserves_fullscreen(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            target = home / ".claude/settings.json"
            target.parent.mkdir()
            canonical = self.settings_for("darwin")
            current_hooks = {
                event: [{"hooks": [{"type": "command", "command": f"orca-{event}"}]}]
                for event in ("Stop", "SessionStart", "PreToolUse")
            }
            current_hooks["PreToolUse"][0]["hooks"].append({
                "type": "command",
                "command": "~/.claude/hooks/authorize-repository.sh",
                "timeout": 99,
            })
            current_hooks["UserPromptSubmit"] = []
            target.write_text(
                json.dumps({
                    "hooks": current_hooks,
                    "tui": "fullscreen",
                    "model": "opus[1m]",
                    "pluginConfigs": {
                        "agents-md@builtin": {"options": {"instructionFiles": "claude-md"}}
                    },
                })
            )
            command = [
                "chezmoi",
                "--source", str(ROOT),
                "--destination", str(home),
                "--override-data", json.dumps({"claude_work_enabled": True, "chezmoi": {"os": "darwin"}}),
                "--persistent-state", str(home / "state.boltdb"),
                "--no-tty",
                "apply", str(target),
            ]
            for _ in range(2):
                result = subprocess.run(
                    command, text=True, capture_output=True, check=False
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                settings = json.loads(target.read_text())
                self.assertEqual(settings, {**canonical, "tui": "fullscreen"})

    def test_telemetry_goes_only_to_the_local_collector_without_content(self) -> None:
        env = self.settings_for("darwin")["env"]
        self.assertEqual(env["CLAUDE_CODE_ENABLE_TELEMETRY"], "1")
        self.assertEqual(env["OTEL_EXPORTER_OTLP_ENDPOINT"], "http://127.0.0.1:4318")
        content_or_other_destinations = [
            name
            for name in env
            if name.startswith("OTEL_LOG_")
            or (
                name.startswith("OTEL_EXPORTER_OTLP_")
                and name.endswith(("_ENDPOINT", "_HEADERS"))
                and name != "OTEL_EXPORTER_OTLP_ENDPOINT"
            )
        ]
        self.assertEqual(content_or_other_destinations, [])


if __name__ == "__main__":
    unittest.main()
