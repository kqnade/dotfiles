#!/usr/bin/env python3
"""Check that the Claude command hook denies destructive deletes and protected pushes."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "dot_claude/hooks/executable_block-dangerous-commands.sh"


class BlockDangerousCommandsTests(unittest.TestCase):
    def decision(self, command: str) -> str | None:
        env = dict(os.environ)
        env["CLAUDE_PROTECTED_BRANCHES"] = "main,master,trunk"
        result = subprocess.run(
            ["bash", str(HOOK)],
            input=json.dumps({"tool_input": {"command": command}}),
            text=True,
            capture_output=True,
            check=False,
            env=env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        if not result.stdout.strip():
            return None
        payload = json.loads(result.stdout)
        return payload["hookSpecificOutput"]["permissionDecision"]

    def assert_denied(self, command: str) -> None:
        self.assertEqual(self.decision(command), "deny", command)

    def test_recursive_force_delete_of_home_root_or_system_paths_is_denied(self) -> None:
        for command in (
            "rm -rf ~",
            "rm -rf /",
            "rm -rf /*",
            "rm -rf $HOME",
            "rm -rf ../..",
            "rm -fr ~",
            "rm -fr '~'",
            "/bin/rm -fr ~",
            "rm -r -f /",
            "rm -f -r /",
            "rm --recursive --force ~",
            "rm --force --recursive ~",
            "rm -r --force ~",
            "rm --recursive -f /",
            "rm -rf /usr",
            "rm -fr /etc",
            "rm -r -f /var/log",
            "rm --recursive --force /bin",
        ):
            with self.subTest(command=command):
                self.assert_denied(command)

    def test_push_to_a_protected_branch_is_denied(self) -> None:
        for command in (
            "git push origin main",
            "git push origin HEAD:main",
            "git push -u origin main",
            "git push --set-upstream origin trunk",
            "git push origin +main",
            "git -C /repo push origin main",
            "git -C/repo push origin trunk",
            "git -c user.name=test push origin main",
            "git -C /repo -c user.name=test push -u origin +main",
            "git push -u origin +trunk",
        ):
            with self.subTest(command=command):
                self.assert_denied(command)

    def test_force_push_without_lease_is_denied(self) -> None:
        self.assert_denied("git push --force origin feature")
        self.assert_denied("git push -f origin feature")


if __name__ == "__main__":
    unittest.main()
