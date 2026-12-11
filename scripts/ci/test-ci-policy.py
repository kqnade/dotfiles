#!/usr/bin/env python3
"""Tests for the required CI status check."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "scripts/ci/ci-policy.py"
BOOTSTRAP_JOBS = (
    "package-bootstrap",
    "linux-bootstrap",
    "macos-bootstrap",
)


def workflow():
    result = subprocess.run(
        ["yq", "-o=json", ".", str(ROOT / ".github/workflows/ci.yml")],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


class WorkflowTests(unittest.TestCase):
    def test_required_check_observes_every_job_even_after_failure(self):
        jobs = workflow()["jobs"]
        result = jobs["ci-result"]
        self.assertEqual(result["name"], "ci-result")
        self.assertEqual(result["if"], "${{ always() }}")
        self.assertEqual(set(result["needs"]), set(jobs) - {"ci-result"})
        self.assertEqual(
            result["steps"][-1]["env"]["NEEDS_JSON"], "${{ toJSON(needs) }}"
        )
        self.assertEqual(
            result["steps"][-1]["run"], "python3 scripts/ci/ci-policy.py check"
        )
        for job in jobs.values():
            self.assertNotIn("continue-on-error", job)
            for step in job.get("steps", []):
                self.assertNotIn("continue-on-error", step)


class PolicyTests(unittest.TestCase):
    def run_check(self, needs):
        return subprocess.run(
            [sys.executable, str(POLICY), "check"],
            capture_output=True,
            env={**os.environ, "NEEDS_JSON": json.dumps(needs)},
            check=False,
        )

    def needs(self, bootstrap):
        return {
            "changes": {"result": "success", "outputs": {"bootstrap": bootstrap}},
            "static": {"result": "success"},
            **{
                name: {"result": "success" if bootstrap == "true" else "skipped"}
                for name in BOOTSTRAP_JOBS
            },
        }

    def test_failures_cancellations_and_unexpected_skips_fail_required_check(self):
        for bootstrap in ("true", "false"):
            good = self.needs(bootstrap)
            for name in good:
                for state in ("failure", "cancelled", "skipped"):
                    if (
                        bootstrap == "false"
                        and name in BOOTSTRAP_JOBS
                        and state == "skipped"
                    ):
                        continue
                    with self.subTest(bootstrap=bootstrap, job=name, state=state):
                        needs = copy.deepcopy(good)
                        needs[name]["result"] = state
                        result = self.run_check(needs)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(name.encode(), result.stderr)


if __name__ == "__main__":
    unittest.main()
