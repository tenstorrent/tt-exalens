# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of `run ci`, which watches the first CI run of an auto-mode case's pull request.
Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import argparse
import contextlib
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

CASE = "20261214-ci"
STAMP = "2026-12-14T10:11:12.1234567Z "
TOUCHED = "test.ttexalens.unit_tests.test_lib.TestLib.test_read"
OTHER = "test.ttexalens.unit_tests.test_other.TestOther.test_write"


def job_log(*failures: tuple[str, str]) -> str:
    """A job log as GitHub serves it: each line stamped, failures in the formats of xmlrunner and of Python 3.10."""
    lines = ["Run python3 -X faulthandler -m xmlrunner discover -v -t . -s test/ttexalens -p '*test*.py'"]
    for header, error in failures:
        lines += ["=" * 70, header, "-" * 70, "Traceback (most recent call last):", f"{error}", ""]
    lines += ["-" * 70, "Ran 12 tests in 3.000s", "", "FAILED (failures=1)"]
    return "".join(f"{STAMP}{line}\n" for line in lines)


TOUCHED_FAILURE = (f"FAIL [0.123s]: test_read ({TOUCHED})", "AssertionError: 1 != 2")
OTHER_FAILURE = ("ERROR: test_write (test.ttexalens.unit_tests.test_other.TestOther)", "RuntimeError: board hung")


class CiLogTest(unittest.TestCase):
    def test_failed_tests_are_read_in_both_formats(self) -> None:
        log = job_log(TOUCHED_FAILURE, OTHER_FAILURE, TOUCHED_FAILURE)
        self.assertEqual(pipeline.ci_tests(log), [TOUCHED, OTHER])

    def test_the_excerpt_is_the_report_of_one_test(self) -> None:
        excerpt = pipeline.ci_excerpt(job_log(TOUCHED_FAILURE, OTHER_FAILURE), TOUCHED)
        self.assertIn("AssertionError: 1 != 2", excerpt)
        self.assertNotIn("board hung", excerpt)
        self.assertNotIn(STAMP, excerpt)


class CiWatchTest(unittest.TestCase):
    """The case is closed and its pull request open; GitHub's answers are made up."""

    log: str
    runs: list[dict[str, Any]]

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        home = temporary / "home"
        places = {"HOME": home, "CASES": home / "cases", "CHECKOUTS": home / "checkouts"}
        patchers: list[Any] = [mock.patch.object(pipeline, name, value) for name, value in places.items()]
        patchers += [
            mock.patch.dict(pipeline.CONFIG, {"pr": {"repo": "owner/repo", "api": "https://api.example"}}),
            mock.patch.dict(os.environ, {"GH_TOKEN": "token"}),
            mock.patch.object(pipeline.time, "sleep"),
            mock.patch.object(pipeline, "github_call", side_effect=self.answer),
            mock.patch.object(pipeline, "github_text", side_effect=lambda url, token: self.log),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.case, checkout = home / "cases" / CASE, home / "checkouts" / CASE
        self.case.mkdir(parents=True)
        checkout.mkdir(parents=True)
        base = self.commit(checkout, "base")
        (checkout / "test" / "ttexalens" / "unit_tests").mkdir(parents=True)
        (checkout / "test" / "ttexalens" / "unit_tests" / "test_lib.py").write_text("")
        self.sha = self.commit(checkout, "test")
        status = {
            "schema": 3,
            "id": CASE,
            "state": "closed",
            "mode": "auto",
            "verdict": "full",
            "iteration": 1,
            "rounds": dict.fromkeys(pipeline.ROUNDS, 0),
            "approvals": {},
            "marks": {},
            "agents": {},
            "base_sha": base,
            "pr": {"url": "https://github.com/owner/repo/pull/1", "pushed": self.sha, "head": self.sha},
        }
        (self.case / "status.json").write_text(json.dumps(status))
        (self.case / "run.jsonl").write_text("")
        self.log = job_log(TOUCHED_FAILURE, OTHER_FAILURE)
        self.runs = [{"id": 7, "name": "On PR", "status": "completed", "conclusion": "failure", "head_sha": self.sha}]

    @staticmethod
    def commit(checkout: Path, message: str) -> str:
        subprocess.run(["git", "init", "--quiet", str(checkout)], check=True)
        subprocess.run(["git", "-C", str(checkout), "add", "-A"], check=True)
        identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(
            ["git", "-C", str(checkout), *identity, "commit", "--quiet", "--allow-empty", "-m", message], check=True
        )
        return pipeline.git(checkout, "rev-parse", "HEAD")

    def answer(self, url: str, token: str = "", *rest: Any) -> Any:
        if "/actions/runs?" in url:
            return {"workflow_runs": self.runs}
        if url.endswith("/jobs?filter=latest&per_page=100"):
            jobs = [{"id": 70, "name": "Ubuntu 22.04 / Test n150", "conclusion": "failure"}]
            return {"jobs": jobs + [{"id": 71, "name": "Ubuntu 22.04 / Build", "conclusion": "success"}]}
        raise AssertionError(f"unexpected call: {url}")

    def watch(self) -> str:
        with contextlib.redirect_stdout(io.StringIO()) as output:
            pipeline.cmd_ci(argparse.Namespace(case=CASE))
        return output.getvalue()

    def edit(self, **fields: Any) -> None:
        status = pipeline.load_status(CASE)
        status.update(fields)
        pipeline.save_status(status)

    def test_closing_asks_for_ci_before_papa_once_the_pull_request_is_open(self) -> None:
        self.assertIn(f"ci {CASE} in the background", pipeline.closing_step(pipeline.load_status(CASE)))

    def test_a_failure_in_a_test_the_branch_changed_starts_another_iteration(self) -> None:
        output = self.watch()
        self.assertIn("**CI:** 1 failing tests the branch changed", output)
        status = pipeline.load_status(CASE)
        self.assertEqual(status["ci"]["touched"], [TOUCHED])
        self.assertEqual(status["ci"]["other"], [OTHER])
        report = Path(status["ci"]["report"])
        self.assertEqual(report.parent, self.case / "ci")
        self.assertIn("AssertionError: 1 != 2", report.read_text())
        self.assertIn(f"advance {CASE} planning", pipeline.closing_step(status))

        self.edit(iteration=2)
        step = pipeline.closing_step(pipeline.load_status(CASE))
        self.assertIn(f"papa {CASE}", step)
        self.assertNotIn("ci ", step)

    def test_failures_only_in_other_tests_are_listed_and_papa_follows(self) -> None:
        self.log = job_log(OTHER_FAILURE)
        self.assertIn("in no test the branch changed", self.watch())
        status = pipeline.load_status(CASE)
        self.assertEqual(status["ci"]["touched"], [])
        self.assertIn(f"papa {CASE}", pipeline.closing_step(status))

    def test_ci_is_watched_once(self) -> None:
        self.watch()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.watch()

    def test_without_a_token_it_is_not_watched(self) -> None:
        with mock.patch.dict(os.environ, {"GH_TOKEN": "", "GITHUB_TOKEN": ""}):
            self.assertIn("not watched: no GH_TOKEN", self.watch())
        self.assertIn(f"papa {CASE}", pipeline.closing_step(pipeline.load_status(CASE)))

    def test_a_run_that_starts_later_is_waited_for(self) -> None:
        later = {"id": 8, "name": "Wheels", "status": "in_progress", "head_sha": self.sha}
        polls = iter([self.runs, self.runs + [later], self.runs + [{**later, "status": "completed"}]])

        def answer(url: str, token: str = "", *rest: Any) -> Any:
            if "/actions/runs?" in url:
                self.runs = next(polls, self.runs)
                return {"workflow_runs": self.runs}
            return self.answer(url, token)

        with mock.patch.object(pipeline, "github_call", side_effect=answer):
            runs, why = pipeline.wait_for_ci("https://api.example", "owner/repo", self.sha, "token")
        self.assertEqual(why, "")
        self.assertEqual([run["id"] for run in runs], [7, 8])

    def test_guided_mode_and_cases_closed_before_do_not_watch(self) -> None:
        self.edit(mode="guided")
        self.assertNotIn("ci ", pipeline.closing_step(pipeline.load_status(CASE)))
        self.edit(mode="auto", papa={"iteration": 1, "proposals": "", "done": True})
        self.assertEqual(pipeline.closing_step(pipeline.load_status(CASE)), "")


class Storage(http.server.BaseHTTPRequestHandler):
    seen: dict[str, str | None] = {}

    def do_GET(self) -> None:
        Storage.seen[self.path] = self.headers.get("Authorization")
        if self.path == "/logs":
            self.send_response(302)
            self.send_header("Location", "/storage")
            self.end_headers()
            return
        body = b"the log"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:
        pass


class GithubTextTest(unittest.TestCase):
    def test_the_token_does_not_follow_the_redirect(self) -> None:
        server = http.server.HTTPServer(("127.0.0.1", 0), Storage)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        text = pipeline.github_text(f"http://127.0.0.1:{server.server_port}/logs", "secret")
        self.assertEqual(text, "the log")
        self.assertEqual(Storage.seen, {"/logs": "Bearer secret", "/storage": None})


if __name__ == "__main__":
    unittest.main()
