#!/usr/bin/env python3

"""Validate machine-readable repository files."""

from __future__ import annotations

import json

from validate_common import ROOT, fail, tracked_files


for path in tracked_files():
    # chezmoi modify_ sources are scripts that print the target file.
    if path.suffix != ".json" or path.name.startswith("modify_"):
        continue
    try:
        json.loads(path.read_text())
    except json.JSONDecodeError as error:
        fail(f"invalid JSON in {path.relative_to(ROOT)}: {error}")
