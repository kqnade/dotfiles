#!/usr/bin/env python3

"""Validate Renovate, checkout-scoped Git, and Neovim lock invariants."""

from __future__ import annotations

import json
import re
import subprocess

from validate_common import ROOT, fail, strip_json_comments


try:
    renovate = json.loads(strip_json_comments((ROOT / "renovate.jsonc").read_text()))
except json.JSONDecodeError as error:
    fail(f"invalid JSONC in renovate.jsonc: {error}")

git_config_probe = subprocess.run(
    [
        "bash",
        "-c",
        """
set -euo pipefail
source scripts/lib/runtime.sh
GIT_CONFIG_COUNT=1 \
GIT_CONFIG_KEY_0=test.existing \
GIT_CONFIG_VALUE_0=preserved \
  dotfiles_with_safe_git_directory /trusted/checkout env
""",
    ],
    cwd=ROOT,
    check=True,
    capture_output=True,
    text=True,
)
git_config_environment = dict(
    line.split("=", 1)
    for line in git_config_probe.stdout.splitlines()
    if "=" in line
)
expected_git_config = {
    "GIT_CONFIG_COUNT": "2",
    "GIT_CONFIG_KEY_0": "test.existing",
    "GIT_CONFIG_VALUE_0": "preserved",
    "GIT_CONFIG_KEY_1": "safe.directory",
    "GIT_CONFIG_VALUE_1": "/trusted/checkout",
}
for key, expected in expected_git_config.items():
    if git_config_environment.get(key) != expected:
        fail(f"checkout-scoped Git config {key} must be {expected!r}")

lazy_lock_path = ROOT / "dot_config/nvim/lazy-lock.json"
try:
    lazy_lock = json.loads(lazy_lock_path.read_text())
except json.JSONDecodeError as error:
    fail(f"invalid Neovim lazy lock: {error}")
if not isinstance(lazy_lock, dict) or not lazy_lock:
    fail("Neovim lazy lock must pin at least one plugin")

plugin_sources = (ROOT / "dot_config/nvim/lua/modules/plugins.lua").read_text()
if 'lazy_lock.pin("lazy.nvim")' not in plugin_sources:
    fail("lazy.nvim bootstrap must checkout its lock commit")
declared_repos = set(re.findall(r'["\']([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)["\']', plugin_sources))
declared_repos.update(
    re.findall(
        r"github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?[\"']",
        plugin_sources,
    )
)
pinned_repos = set()
for plugin_name, pin in lazy_lock.items():
    if not isinstance(pin, dict):
        fail(f"{plugin_name} lock entry must be an object")
    unexpected = set(pin) - {"branch", "commit", "repository", "version"}
    if unexpected:
        fail(f"{plugin_name} lock entry has unsupported fields: {sorted(unexpected)}")
    repository = pin.get("repository")
    commit = pin.get("commit")
    branch = pin.get("branch")
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        fail(f"{plugin_name} repository must be owner/name")
    if repository.split("/", 1)[1] != plugin_name:
        fail(f"{plugin_name} must use its repository name")
    if not isinstance(branch, str) or not branch or branch.startswith("refs/"):
        fail(f"{plugin_name} branch must be a short ref")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        fail(f"{plugin_name} commit must be a 40-character sha")
    version = pin.get("version")
    if version is not None and not re.fullmatch(r"v\d+\.\d+\.\d+", version):
        fail(f"{plugin_name} version must be a stable vX.Y.Z tag")
    pinned_repos.add(repository)
if declared_repos != pinned_repos:
    fail(
        "Neovim lazy lock must pin exactly the declared plugins: "
        f"missing={sorted(declared_repos - pinned_repos)}, "
        f"unexpected={sorted(pinned_repos - declared_repos)}"
    )

lazy_managers = [
    manager
    for manager in renovate.get("customManagers", [])
    if any("lazy-lock" in pattern for pattern in manager.get("managerFilePatterns", []))
]
if len(lazy_managers) != 2:
    fail("Renovate must bump both branch and release pins in the Neovim lazy lock")


def renovate_pattern(pattern: str) -> str:
    return pattern.replace("(?<", "(?P<")


for line in lazy_lock_path.read_text().splitlines():
    if '"repository"' not in line:
        continue
    matched = [
        manager["datasourceTemplate"] + ("+version" if "versioningTemplate" in manager else "")
        for manager in lazy_managers
        if any(re.search(renovate_pattern(pattern), line) for pattern in manager["matchStrings"])
    ]
    if matched != (["git-refs+version"] if '"version"' in line else ["git-refs"]):
        fail(f"Neovim lazy lock line is not exclusively Renovate-managed: {line}")

print("validated Renovate, checkout-scoped Git, and Neovim lock invariants")
