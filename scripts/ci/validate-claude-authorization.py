#!/usr/bin/env python3

"""Validate Claude repository authorization and launcher invariants."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

from client_runtime_fixture import deploy_client_runtime
from validate_common import ROOT, fail


claude_repository_guard = (
    ROOT / "dot_claude/hooks/executable_authorize-repository.sh"
)


def run_claude_repository_guard(
    repository: Path, event_name: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(claude_repository_guard)],
        cwd=repository,
        input=json.dumps(
            {
                "cwd": str(repository),
                "hook_event_name": event_name,
                "prompt": "test",
            }
        ),
        text=True,
        capture_output=True,
        check=False,
    )


def create_test_repository(
    parent: Path, name: str, remote_url: str | None
) -> Path:
    repository = parent / name
    subprocess.run(
        ["git", "init", "-q", "-b", "trunk", str(repository)],
        check=True,
    )
    if remote_url is not None:
        subprocess.run(
            [
                "git",
                "-C",
                str(repository),
                "config",
                "remote.origin.url",
                remote_url,
            ],
            check=True,
        )
    return repository


with tempfile.TemporaryDirectory() as temp_dir:
    test_root = Path(temp_dir)
    allowed_repository = create_test_repository(
        test_root,
        "allowed-repository",
        "git@github.com:livesense-inc/example.git",
    )
    allowed_prompt = run_claude_repository_guard(
        allowed_repository, "UserPromptSubmit"
    )
    if allowed_prompt.returncode != 0:
        fail("Claude must be available in livesense-inc repositories")

    for event in ("preToolUse", "beforeSubmitPrompt"):
        cursor_result = subprocess.run(
            ["bash", str(claude_repository_guard)],
            cwd=test_root,
            input=json.dumps({
                "hook_event_name": event,
                "cursor_version": "3.0.0",
                "workspace_roots": [str(test_root)],
            }),
            text=True, capture_output=True, check=False,
        )
        if cursor_result.returncode != 0:
            fail(f"Claude's repository hook must not block Cursor's {event}")

    missing_cwd_prompt = subprocess.run(
        ["bash", str(claude_repository_guard)],
        cwd=allowed_repository,
        input=json.dumps(
            {
                "hook_event_name": "UserPromptSubmit",
                "prompt": "test",
            }
        ),
        text=True,
        capture_output=True,
        check=False,
    )
    if missing_cwd_prompt.returncode != 2:
        fail("Claude repository authorization must reject missing hook input cwd")
    if "hook input cwd is missing or invalid" not in missing_cwd_prompt.stderr:
        fail("Claude repository authorization must report an invalid hook cwd")

    malformed_prompt = subprocess.run(
        ["bash", str(claude_repository_guard)],
        cwd=allowed_repository,
        input="not-json",
        text=True,
        capture_output=True,
        check=False,
    )
    if malformed_prompt.returncode != 2:
        fail("Claude repository authorization must reject malformed hook input")

    launcher_home = test_root / "launcher-home"
    deploy_client_runtime(launcher_home, {"claude_work_enabled": True})
    launcher_hooks = launcher_home / ".claude/hooks"
    launcher_hooks.mkdir(parents=True)
    launcher_guard = launcher_hooks / "authorize-repository.sh"
    launcher_guard.write_bytes(claude_repository_guard.read_bytes())
    launcher_guard.chmod(0o755)
    launcher_bin = test_root / "launcher-bin"
    launcher_bin.mkdir()
    launcher_stub = launcher_bin / "claude"
    launcher_stub.write_text(
        "#!/bin/sh\n"
        "printf 'config=%s\\n' \"${CLAUDE_CONFIG_DIR-}\" >\"$HOME/claude-launch.env\"\n"
        "exit 0\n"
    )
    launcher_stub.chmod(0o755)
    launcher_env = dict(os.environ)
    launcher_env.update(
        HOME=str(launcher_home),
        PATH=f"{launcher_bin}:/usr/bin:/bin",
        GITHUB_PERSONAL_ACCESS_TOKEN="test-token",
        CLAUDE_CONFIG_DIR=str(launcher_home / "wrong-config"),
    )
    outside_launch = subprocess.run(
        [
            "zsh",
            "-c",
            f"source {ROOT / 'dot_config/zsh/functions/claude.zsh'}; claude --version",
        ],
        cwd=test_root,
        env=launcher_env,
        text=True,
        capture_output=True,
        check=False,
    )
    if outside_launch.returncode != 0:
        fail(
            "Claude launcher must start outside company repositories: "
            f"{outside_launch.stderr}"
        )
    outside_record = (launcher_home / "claude-launch.env").read_text().splitlines()
    if f"config={launcher_home / '.claude'}" not in outside_record:
        fail("Claude must keep its managed configuration directory")
