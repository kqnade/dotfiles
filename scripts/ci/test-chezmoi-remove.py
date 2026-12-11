#!/usr/bin/env python3
"""Keep .chezmoiremove from deleting user-owned files beside retired targets."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
RETIRED_SKILL_LINKS = ("assumption-pruning", "remove-conversation-residue")
USER_OWNED = {
    ".agents/rules/user.md": "user rule\n",
    ".agents/skills/user/SKILL.md": "user skill\n",
    ".agents/skills/assumption-pruning/user.md": "user notes\n",
    ".agents/skills/context-handoff/user.md": "user notes\n",
    ".agents/skills/evidence-review/user.md": "user notes\n",
    ".agents/skills/sanitize-artifacts/user.md": "user notes\n",
    ".agents/skills/test-driven-development/user.md": "user notes\n",
    ".agents/skills/yomiyasu/user.md": "user notes\n",
    ".agents/skills/remove-conversation-residue/user.md": "user notes\n",
    ".claude/agents/user.md": "user agent\n",
    ".claude/rules/user.md": "user Claude rule\n",
    ".claude/skills/learned/user.md": "user notes\n",
    ".pi/agent/auth.json": '{"credential":"placeholder"}\n',
    ".pi/agent/sessions/example.jsonl": '{"type":"session"}\n',
    ".pi/agent/extensions/user.ts": "user extension\n",
    ".codex/auth.json": '{"credential":"placeholder"}\n',
    ".codex/agents/user.toml": "user agent\n",
    ".config/opencode/user.md": "user configuration\n",
    ".config/deepseek-harness/work/user.yml": "user configuration\n",
    ".dsh/personal/.credentials.yaml": "credential: placeholder\n",
    ".dsh/personal/profiles/tui/cordis.patch.yml": "user setting\n",
    ".dsh/work/sessions/example.json": "{}\n",
    ".config/cmux/session-state.json": "session\n",
    ".config/project-maker/custom.txt": "custom\n",
    ".config/project-maker/templates/rust/custom.txt": "notes\n",
}


def remove_entries():
    entries = []
    for line in (ROOT / ".chezmoiremove").read_text().splitlines():
        entry = line.strip()
        if entry and not entry.startswith("#"):
            entries.append(entry)
    return entries


class ChezmoiRemoveTests(unittest.TestCase):
    def test_entries_do_not_name_parents_of_other_entries(self):
        entries = remove_entries()
        for parent in entries:
            children = [child for child in entries if child.startswith(parent + "/")]
            self.assertEqual(children, [], parent)

    def test_apply_keeps_user_owned_files_beside_removed_targets(self):
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary)
            home = temp / "home"
            home.mkdir()
            for relative, contents in USER_OWNED.items():
                path = home / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(contents)
            for relative in remove_entries():
                path = home / relative
                if not path.exists():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("outdated managed file\n")
            for name in RETIRED_SKILL_LINKS:
                link = home / ".claude/skills" / name
                link.unlink(missing_ok=True)
                link.symlink_to(f"../../.agents/skills/{name}")
            result = subprocess.run(
                [
                    "chezmoi",
                    "--source",
                    str(ROOT),
                    "--destination",
                    str(home),
                    "--override-data",
                    '{"claude_work_enabled":false}',
                    "--persistent-state",
                    str(temp / "state.boltdb"),
                    "--no-tty",
                    "apply",
                    "--include=remove",
                ],
                cwd=home,
                env={
                    **os.environ,
                    "HOME": str(home),
                    "XDG_CACHE_HOME": str(temp / "cache"),
                    "XDG_CONFIG_HOME": str(temp / "config"),
                    "XDG_DATA_HOME": str(temp / "data"),
                },
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            for relative, contents in USER_OWNED.items():
                self.assertEqual((home / relative).read_text(), contents, relative)


if __name__ == "__main__":
    unittest.main()
