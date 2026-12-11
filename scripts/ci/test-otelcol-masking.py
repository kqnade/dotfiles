#!/usr/bin/env python3
"""Behavior tests for the telemetry masking done by the local collector."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.request


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "dot_config/otelcol/config.yaml"

GHQ = "/Users/alice/repos/github.com/"
WORK_REPOSITORY = "livesense-inc/app"
PERSONAL_CHECKOUT = GHQ + "alice/dotfiles"
T3_WORKTREE = ".t3/worktrees/app/feature-x"
BRANCH = "refs/heads/feature/campaign"


def hashed(value: str) -> str:
    return "sha256:" + hashlib.sha256(value.encode()).hexdigest()


def attribute_value(value: object) -> dict:
    if isinstance(value, list):
        return {"arrayValue": {"values": [attribute_value(item) for item in value]}}
    return {"stringValue": value}


def attributes(items: dict[str, object]) -> list[dict]:
    return [{"key": key, "value": attribute_value(value)} for key, value in items.items()]


def resource(service_name: str | None, extra: dict[str, object] | None = None) -> dict:
    items = dict(extra or {})
    if service_name is not None:
        items["service.name"] = service_name
    return {"attributes": attributes(items)}


def span(name: str, items: dict[str, object], **fields: object) -> dict:
    return {
        "traceId": "5b8efff798038103d269b633813fc60c",
        "spanId": "eee19b7ec3c1b174",
        "name": name,
        "kind": 1,
        "startTimeUnixNano": "1700000000000000000",
        "endTimeUnixNano": "1700000001000000000",
        "attributes": attributes(items),
        **fields,
    }


def log_record(body: object, items: dict[str, object]) -> dict:
    return {
        "timeUnixNano": "1700000000000000000",
        "body": attribute_value(body),
        "attributes": attributes(items),
    }


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def flatten(items: list[dict]) -> dict[str, object]:
    return {
        item["key"]: next(iter(item["value"].values())) if item["value"] else None
        for item in items
    }


class CollectorMaskingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        directory = Path(cls.temp.name)
        output = directory / "exported.jsonl"
        port = free_port()
        override = directory / "test.yaml"
        override.write_text(
            json.dumps(
                {
                    "receivers": {
                        "otlp": {"protocols": {"http": {"endpoint": f"127.0.0.1:{port}"}}}
                    },
                    "exporters": {"file/test": {"path": str(output)}},
                    "service": {
                        "pipelines": {
                            signal: {"exporters": ["file/test"]}
                            for signal in ("traces", "metrics", "logs")
                        }
                    },
                }
            )
        )
        binary = subprocess.run(
            ["mise", "which", "otelcol-contrib"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        ).stdout.strip()
        environment = {**os.environ, "NEW_RELIC_LICENSE_KEY": "test-key"}
        cls.collector = subprocess.Popen(
            [binary, f"--config=file:{CONFIG}", f"--config=file:{override}"],
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            cls.wait_for_port(port)
            cls.send(port)
            cls.records = cls.read_exports(output)
        finally:
            cls.collector.terminate()
            cls.collector.communicate(timeout=10)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    @classmethod
    def wait_for_port(cls, port: int) -> None:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if cls.collector.poll() is not None:
                raise AssertionError(cls.collector.communicate()[1])
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    return
            time.sleep(0.1)
        raise AssertionError("collector did not listen in time")

    @classmethod
    def send(cls, port: int) -> None:
        work_span = span(
            "runGitCommand",
            {
                "git.cwd": GHQ + WORK_REPOSITORY,
                "checkpoint.to_ref": BRANCH,
                "git.args": ["-C", GHQ + WORK_REPOSITORY, "status"],
                "db.query.text": "select * from threads",
                "process.command": "git",
                "url.full": "https://github.com/Livesense-Inc/App/pulls",
            },
            status={"code": 2, "message": f"ENOENT: open '{GHQ}jobtalk/site/a.md'"},
            events=[
                {
                    "timeUnixNano": "1700000000500000000",
                    "name": "exception",
                    "attributes": attributes(
                        {
                            "exception.message": "open C:\\Users\\alice\\repos\\livesense-inc\\app\\x.ts failed",
                            "exception.stacktrace": f"at read ({GHQ}{WORK_REPOSITORY}/x.ts:1)",
                        }
                    ),
                }
            ],
        )
        personal_span = span(
            "runGitCommand",
            {"git.cwd": PERSONAL_CHECKOUT, "checkpoint.to_ref": BRANCH},
            status={"code": 2, "message": f"ENOENT: open '{PERSONAL_CHECKOUT}/a.md'"},
        )
        worktree_span = span(
            "runGitCommand",
            {"git.cwd": "/Users/alice/" + T3_WORKTREE, "checkpoint.from_ref": BRANCH},
        )
        payloads = {
            "traces": {
                "resourceSpans": [
                    {
                        "resource": resource("t3code-server", {"host.name": "laptop"}),
                        "scopeSpans": [{"spans": [work_span, personal_span, worktree_span]}],
                    },
                    {
                        "resource": resource("unrelated-app"),
                        "scopeSpans": [{"spans": [span("unrelated", {})]}],
                    },
                    {
                        "resource": resource(None),
                        "scopeSpans": [{"spans": [span("anonymous", {})]}],
                    },
                ]
            },
            "metrics": {
                "resourceMetrics": [
                    {
                        "resource": resource(
                            "claude-code",
                            {
                                "user.email": "alice@example.com",
                                "user.name": "alice",
                                "organization.id": "org-1",
                                "session.id": "session-1",
                            },
                        ),
                        "scopeMetrics": [
                            {
                                "metrics": [
                                    {
                                        "name": "claude_code.token.usage",
                                        "sum": {
                                            "aggregationTemporality": 1,
                                            "isMonotonic": True,
                                            "dataPoints": [
                                                {
                                                    "asInt": "42",
                                                    "timeUnixNano": "1700000000000000000",
                                                    "attributes": attributes(
                                                        {
                                                            "model": "claude-opus-5-5",
                                                            "type": "input",
                                                            "user.account_uuid": "account-1",
                                                        }
                                                    ),
                                                }
                                            ],
                                        },
                                    }
                                ]
                            }
                        ],
                    }
                ]
            },
            "logs": {
                "resourceLogs": [
                    {
                        "resource": resource("claude-code"),
                        "scopeLogs": [
                            {
                                "logRecords": [
                                    log_record(
                                        f"read {GHQ}{WORK_REPOSITORY}/README.md",
                                        {
                                            "event.name": "tool_result",
                                            "tool_name": "Read",
                                            "user.email": "alice@example.com",
                                        },
                                    ),
                                    log_record(
                                        ["read", f"{GHQ}{WORK_REPOSITORY}/README.md"],
                                        {"event.name": "list_body"},
                                    ),
                                    log_record(
                                        f"see https://github.com/alice/dotfiles/pull/1 in ~/{T3_WORKTREE}",
                                        {"event.name": "personal"},
                                    ),
                                ]
                            }
                        ],
                    }
                ]
            },
        }
        for signal, payload in payloads.items():
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/v1/{signal}",
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                if response.status != 200:
                    raise AssertionError(f"{signal} returned {response.status}")

    @classmethod
    def read_exports(cls, output: Path) -> list[dict]:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if output.exists():
                records = [json.loads(line) for line in output.read_text().splitlines() if line]
                signals = {key for record in records for key in record}
                if {"resourceSpans", "resourceMetrics", "resourceLogs"} <= signals:
                    return records
            time.sleep(0.2)
        raise AssertionError("collector did not export every signal in time")

    def collected(self, key: str) -> list[dict]:
        return [item for record in self.records for item in record.get(key, [])]

    def spans(self) -> list[dict]:
        (exported,) = self.collected("resourceSpans")
        return exported["scopeSpans"][0]["spans"]

    def test_checkout_branch_and_url_values_are_hashed_whole(self) -> None:
        work, personal, worktree = (flatten(item["attributes"]) for item in self.spans())
        self.assertEqual(work["git.cwd"], hashed(GHQ + WORK_REPOSITORY))
        self.assertEqual(work["checkpoint.to_ref"], hashed(BRANCH))
        self.assertEqual(work["url.full"], hashed("https://github.com/Livesense-Inc/App/pulls"))
        self.assertEqual(personal, {"git.cwd": hashed(PERSONAL_CHECKOUT), "checkpoint.to_ref": hashed(BRANCH)})
        self.assertEqual(
            worktree,
            {"git.cwd": hashed("/Users/alice/" + T3_WORKTREE), "checkpoint.from_ref": hashed(BRANCH)},
        )

    def test_paths_and_repositories_inside_text_are_hashed(self) -> None:
        work_span, personal_span, _ = self.spans()
        items = flatten(work_span["attributes"])
        self.assertEqual(
            [value for key, value in sorted(items.items()) if key.startswith("git.args")],
            ["-C", hashed(GHQ + WORK_REPOSITORY), "status"],
        )
        self.assertEqual(
            work_span["status"]["message"],
            f"ENOENT: open '{hashed(GHQ + 'jobtalk/site/a.md')}'",
        )
        self.assertEqual(
            personal_span["status"]["message"],
            f"ENOENT: open '{hashed(PERSONAL_CHECKOUT + '/a.md')}'",
        )
        (event,) = work_span["events"]
        self.assertEqual(
            flatten(event["attributes"]),
            {"exception.message": "open " + hashed("C:\\Users\\alice\\repos\\livesense-inc\\app\\x.ts") + " failed"},
        )

    def test_content_and_identity_attributes_are_removed(self) -> None:
        (exported,) = self.collected("resourceSpans")
        self.assertEqual(flatten(exported["resource"]["attributes"])["host.name"], "laptop")
        items = flatten(self.spans()[0]["attributes"])
        self.assertNotIn("db.query.text", items)
        self.assertEqual(items["process.command"], "git")

        (exported,) = self.collected("resourceMetrics")
        self.assertEqual(flatten(exported["resource"]["attributes"]), {
            "session.id": "session-1",
            "service.name": "claude-code",
        })
        (metric,) = exported["scopeMetrics"][0]["metrics"]
        (point,) = metric["sum"]["dataPoints"]
        self.assertEqual(flatten(point["attributes"]), {"model": "claude-opus-5-5", "type": "input"})

    def test_log_bodies_and_attributes_are_masked(self) -> None:
        (exported,) = self.collected("resourceLogs")
        string_body, list_body, personal = exported["scopeLogs"][0]["logRecords"]
        self.assertEqual(
            string_body["body"]["stringValue"],
            f"read {hashed(GHQ + WORK_REPOSITORY + '/README.md')}",
        )
        self.assertEqual(
            flatten(string_body["attributes"]),
            {"event.name": "tool_result", "tool_name": "Read"},
        )
        list_text = list_body["body"]["stringValue"]
        self.assertNotIn("/Users/", list_text)
        self.assertIn(hashed(GHQ + WORK_REPOSITORY + "/README.md"), list_text)
        self.assertEqual(
            personal["body"]["stringValue"],
            "see https://" + hashed("github.com/alice/dotfiles/pull/1")
            + " in ~/" + hashed(T3_WORKTREE),
        )

    def test_telemetry_from_other_services_is_dropped(self) -> None:
        names = {
            flatten(item["resource"]["attributes"]).get("service.name")
            for key in ("resourceSpans", "resourceMetrics", "resourceLogs")
            for item in self.collected(key)
        }
        self.assertEqual(names, {"t3code-server", "claude-code"})


if __name__ == "__main__":
    unittest.main()
