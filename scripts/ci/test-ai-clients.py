#!/usr/bin/env python3
"""Check that work Claude stays opt-in and applies keep user-owned client config."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]


class AIClientTests(unittest.TestCase):
    def test_disabled_opt_in_leaves_existing_claude_files_alone(self):
        source_guard = ROOT / "dot_claude/hooks/executable_authorize-repository.sh"
        for imported_hook in (False, True):
            with (
                self.subTest(imported_hook=imported_hook),
                tempfile.TemporaryDirectory() as temporary,
            ):
                temp = Path(temporary).resolve()
                home = temp / "home"
                claude = home / ".claude"
                user_files = {
                    claude / "settings.json": '{"hooks":{"PreToolUse":[]},"runtime":"preserve"}',
                    claude / "CLAUDE.md": "user instructions\n",
                }
                guard = claude / "hooks/authorize-repository.sh"
                guard.parent.mkdir(parents=True)
                for path, contents in user_files.items():
                    path.write_text(contents)
                if imported_hook:
                    guard.write_text("#!/bin/bash\nexit 2\n")
                existing = set(claude.rglob("*"))
                result = subprocess.run(
                    ["chezmoi", "--source", str(ROOT), "--destination", str(home),
                     "--override-data", '{"claude_work_enabled":false}',
                     "--persistent-state", str(temp / "state.boltdb"),
                     "--no-tty", "apply", "--exclude=externals"],
                    cwd=home,
                    env={**os.environ, "HOME": str(home),
                         "XDG_CACHE_HOME": str(temp / "cache"),
                         "XDG_CONFIG_HOME": str(temp / "config"),
                         "XDG_DATA_HOME": str(temp / "data")},
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(set(claude.rglob("*")), existing)
                for path, contents in user_files.items():
                    self.assertEqual(path.read_text(), contents, path)
                if imported_hook:
                    self.assertEqual(guard.read_bytes(), source_guard.read_bytes())

    def test_repeated_chezmoi_init_keeps_the_opt_in_off_unless_selected(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            config = home / "config/chezmoi.toml"
            config.parent.mkdir()
            environment = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
                           "XDG_DATA_HOME": str(home / "data"), "XDG_CACHE_HOME": str(home / "cache")}
            for value, expected in (("", False), ("true", True), ("", True), ("false", False), ("", False)):
                result = subprocess.run(
                    ["chezmoi", "--source", str(ROOT), "--destination", str(home),
                     "--config", str(config), "--persistent-state", str(home / "state.boltdb"),
                     "--no-tty", "init"],
                    env={**environment, "DOTFILES_CLAUDE_WORK_ENABLED": value},
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIs(tomllib.loads(config.read_text())["data"]["claude_work_enabled"], expected)

    def test_cursor_mcp_apply_keeps_user_servers_and_settings(self):
        user_config = {
            "mcpServers": {"user": {"command": "user-server", "args": ["--flag"]}},
            "userSetting": True,
        }
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary).resolve()

            def apply(home):
                result = subprocess.run(
                    ["chezmoi", "--source", str(ROOT), "--destination", str(home),
                     "--override-data", '{"claude_work_enabled":false}',
                     "--persistent-state", str(home / "state.boltdb"),
                     "--no-tty", "apply", str(home / ".cursor")],
                    cwd=home,
                    env={**os.environ, "HOME": str(home),
                         "XDG_CACHE_HOME": str(home / "cache"),
                         "XDG_CONFIG_HOME": str(home / "config"),
                         "XDG_DATA_HOME": str(home / "data")},
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads((home / ".cursor/mcp.json").read_text())

            fresh_home = temp / "fresh"
            fresh_home.mkdir()
            managed = apply(fresh_home)
            user_home = temp / "user"
            (user_home / ".cursor").mkdir(parents=True)
            (user_home / ".cursor/mcp.json").write_text(json.dumps(user_config))
            expected = {
                **managed,
                **user_config,
                "mcpServers": {**managed["mcpServers"], **user_config["mcpServers"]},
            }
            for _ in range(2):
                self.assertEqual(apply(user_home), expected)


if __name__ == "__main__":
    unittest.main()
