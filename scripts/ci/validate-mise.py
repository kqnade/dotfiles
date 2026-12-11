#!/usr/bin/env python3

"""Validate the v2 mise manifest and its multi-platform lockfile."""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PLATFORMS = ("macos-arm64", "macos-x64", "linux-x64")

NON_URL_LOCKS = {"rust"}

def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def load_toml(path: Path) -> dict[str, Any]:
    with path.open("rb") as stream:
        return tomllib.load(stream)


def configured_version(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("version"), str):
        return value["version"]
    fail(f"tool entry has no explicit version: {value!r}")


def active_on(value: Any, platform: str) -> bool:
    if not isinstance(value, dict) or "os" not in value:
        return True

    os_name, arch = platform.split("-", 1)
    for selector in value["os"]:
        if selector == os_name or selector == f"{os_name}/{arch}":
            return True
    return False


config = load_toml(ROOT / "mise.toml")
bootstrap_config = load_toml(ROOT / "mise/config.toml")
overlapping_sections = set(config) & set(bootstrap_config)
if overlapping_sections:
    fail(
        "split mise manifests must own disjoint top-level sections: "
        f"{sorted(overlapping_sections)}"
    )
config.update(bootstrap_config)
lock = load_toml(ROOT / "mise.lock")

settings = config.get("settings", {})
if settings.get("lockfile") is not True:
    fail("repository mise.toml must keep lockfile generation enabled")

packages = config.get("bootstrap", {}).get("packages", {})
if any(version != "latest" for version in packages.values()):
    fail("bootstrap packages must use the package manager's current version")

tools = dict(config.get("tools", {}))
work_manifest = load_toml(ROOT / "mise.work.toml")
work_lock = load_toml(ROOT / "mise.work.lock")
if set(work_lock.get("tools", {})) != set(work_manifest["tools"]):
    fail("work lockfile must contain exactly the opted-in tools")
if set(lock["tools"]) & set(work_lock["tools"]):
    fail("standard and work lockfiles must not overlap")
lock["tools"].update(work_lock["tools"])
tools.update(work_manifest["tools"])
tool_names = set(tools)
for name, value in tools.items():
    version = configured_version(value)
    if version in {"latest", "stable", "lts"} or any(char in version for char in "*^~"):
        fail(f"{name} is not explicitly pinned: {version}")

mole = tools["http:mole"]
if not isinstance(mole, dict):
    fail("Mole must be configured with archive fields")
if not isinstance(mole.get("url"), str) or not re.fullmatch(r"https://[^/\s]+(?:/.*)?", mole["url"]):
    fail("Mole must use an HTTPS archive URL")
if not isinstance(mole.get("checksum"), str) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", mole["checksum"]):
    fail("Mole must define a SHA-256 archive checksum")
if type(mole.get("strip_components")) is not int:
    fail("Mole strip_components must be an integer")
for field in ("bin_path", "postinstall"):
    if not isinstance(mole.get(field), str) or not mole[field].strip():
        fail(f"Mole {field} must be a non-empty string")

lock_tools = lock.get("tools", {})
lock_platforms = {
    "-".join(key.removeprefix("platforms.").split("-")[:2])
    for entries in lock_tools.values()
    for entry in entries
    for key in entry
    if key.startswith("platforms.")
}
if lock_platforms != set(PLATFORMS):
    fail(f"mise.lock platforms must be exactly {PLATFORMS!r}")
if set(lock_tools) != tool_names:
    fail(
        "lockfile tool set mismatch; "
        f"missing={sorted(tool_names - set(lock_tools))}, "
        f"unexpected={sorted(set(lock_tools) - tool_names)}"
    )

for name, value in tools.items():
    requested_version = configured_version(value)
    locked_entries = lock_tools[name]
    requested_entries = [
        entry for entry in locked_entries if entry.get("version") == requested_version
    ]
    if not requested_entries:
        fail(f"{name}@{requested_version} is not present in mise.lock")

    backend = requested_entries[-1].get("backend", name)
    source_backend = backend.startswith(("cargo:", "npm:"))
    if source_backend or name in NON_URL_LOCKS:
        continue

    for platform in PLATFORMS:
        if not active_on(value, platform):
            continue
        key = f"platforms.{platform}"
        if not any(entry.get(key, {}).get("url") for entry in requested_entries):
            fail(f"{name}@{requested_version} has no locked URL for {platform}")

print(f"validated {len(tools)} pinned tools across {len(PLATFORMS)} platforms")
