#!/usr/bin/env python3
"""Offline behavior tests for the standalone mise installer."""

from __future__ import annotations

from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class InstallTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.mise = self.root / "home/.local/bin/mise"
        self.mise.parent.mkdir(parents=True)
        payload = self.root / "payload"
        payload.write_text("#!/bin/sh\nexit 99\n")
        self.stub(
            "uname",
            '#!/bin/sh\ncase "$1" in\n-s) echo Darwin;;\n-m) echo arm64;;\nesac\n',
        )
        self.stub(
            "curl",
            """#!/bin/sh
while test "$#" -gt 0; do
  if test "$1" = -o; then
    cp "$PAYLOAD" "$2"
    exit "${CURL_STATUS:-0}"
  fi
  shift
done
exit 98
""",
        )
        self.env = {
            "HOME": str(self.root / "home"),
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "PAYLOAD": str(payload),
            "DOTFILES_MISE_BIN": str(self.mise),
        }

    def stub(self, name: str, script: str):
        executable = self.bin / name
        executable.write_text(script)
        executable.chmod(0o755)

    def test_failed_download_or_checksum_preserves_installed_mise(self):
        original = '#!/bin/sh\nif test "$1" = --version; then echo 2020.1.1; fi\n'
        for failure, curl_status, message in (
            ("download", "22", "Failed to download"),
            ("checksum", "0", "checksum verification failed"),
        ):
            with self.subTest(failure=failure):
                self.mise.write_text(original)
                self.mise.chmod(0o755)
                result = subprocess.run(
                    ["bash", str(ROOT / "install.sh"), "--mise-only"],
                    cwd=self.root,
                    env={**self.env, "CURL_STATUS": curl_status},
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertEqual(self.mise.read_text(), original)
                self.assertEqual(list(self.mise.parent.iterdir()), [self.mise])


if __name__ == "__main__":
    unittest.main()
