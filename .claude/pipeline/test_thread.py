# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of the review threads: the role answers a review, the reviewer replies to each answer, and the two go on
while a reply keeps findings open, up to caps.thread replies. The plan thread is between the planner and the plan
reviewer; the code threads are between the roles and each code reviewer, which also has the last word on the commit.
Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

CASE = "20261218-thread"
START = datetime.datetime(2026, 12, 18, 12, 0, tzinfo=datetime.timezone.utc).timestamp()


class ThreadTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        home = temporary / "home"
        paths = {"HOME": home, "CASES": home / "cases", "CHECKOUTS": home / "checkouts", "BUDGET": home / "budget"}
        for name, value in paths.items():
            patcher = mock.patch.object(pipeline, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        unclaimed = mock.patch.object(pipeline, "claim", return_value=False)
        unclaimed.start()
        self.addCleanup(unclaimed.stop)
        self.case = home / "cases" / CASE
        (self.case / "review").mkdir(parents=True)
        (self.case / "findings").mkdir()
        status = {
            "schema": 3,
            "id": CASE,
            "state": "planning",
            "mode": "auto",
            "verdict": "full",
            "iteration": 1,
            "branch": "user/thread",
            "base_sha": "0123456789abcdef",
            "rounds": dict.fromkeys(pipeline.ROUNDS, 0),
            "approvals": {},
            "agents": {"planner": "planner-1", "reviewer": "reviewer-1"},
        }
        (self.case / "status.json").write_text(json.dumps(status))
        (self.case / "run.jsonl").write_text("")
        for name in ("issue.md", "design.md", "plan.md"):
            (self.case / name).write_text(f"# {name}\n")
        self.write("01-plan.md", "Must-address: 1   Respond-or-justify: 1   Optional: 0\n", minute=1)

    def write(self, name: str, text: str, minute: int) -> Path:
        path = self.case / "review" / name
        path.write_text(f"# Review, case {CASE}\n\n{text}")
        os.utime(path, (START + minute * 60, START + minute * 60))
        return path

    def planner_returns(self, minute: int) -> None:
        moment = datetime.datetime.fromtimestamp(START + minute * 60, datetime.timezone.utc)
        with (self.case / "run.jsonl").open("a") as stream:
            stream.write(json.dumps({"time": moment.isoformat(), "event": "return", "role": "planner"}) + "\n")

    def step(self) -> str:
        return pipeline.thread_step(pipeline.load_status(CASE))

    def test_the_planner_answers_the_review_first(self) -> None:
        self.assertIn("planner has not answered 01-plan.md", self.step())
        self.assertIn("--resume planner-1", self.step())

    def test_then_the_reviewer_replies(self) -> None:
        self.planner_returns(minute=2)
        self.assertIn("reviewer --mode reply --resume reviewer-1", self.step())

    def test_a_reply_that_keeps_findings_open_goes_back_to_the_planner(self) -> None:
        self.planner_returns(minute=2)
        self.write("02-reply.md", "Open: 1\n\n- Wrong core: open - the answer cites no run\n", minute=3)
        self.assertIn("planner has not answered 02-reply.md", self.step())
        self.planner_returns(minute=4)
        self.assertIn("--mode reply", self.step())

    def test_a_reply_that_closes_everything_ends_the_thread(self) -> None:
        self.planner_returns(minute=2)
        self.write("02-reply.md", "Open: 0\n\n- Wrong core: closed - the plan now checks it\n", minute=3)
        self.assertEqual(self.step(), "")

    def test_open_lines_count_when_the_open_line_is_missing(self) -> None:
        reply = self.write("02-reply.md", "- Wrong core: open - no evidence\n- Name: closed - renamed\n", minute=3)
        self.assertEqual(pipeline.still_open(reply), 1)

    def test_a_review_without_findings_needs_no_thread(self) -> None:
        self.write("01-plan.md", "Must-address: 0   Respond-or-justify: 0   Optional: 2\n", minute=1)
        self.assertEqual(self.step(), "")

    def test_a_later_code_review_ends_the_thread(self) -> None:
        self.write("02-diff.md", "Must-address: 1   Respond-or-justify: 0   Optional: 0\n", minute=5)
        self.assertEqual(self.step(), "")

    def test_the_cap_ends_the_thread_and_names_what_is_open(self) -> None:
        status = pipeline.load_status(CASE)
        status["rounds"]["thread"] = pipeline.CONFIG["caps"]["thread"]
        pipeline.save_status(status)
        self.planner_returns(minute=2)
        self.write("02-reply.md", "Open: 2\n", minute=3)
        status = pipeline.load_status(CASE)
        self.assertEqual(pipeline.thread_step(status), "")
        self.assertIn("Open findings", pipeline.thread_left_open(status))
        reply = argparse.Namespace(mode="reply", after=None)
        self.assertIn("caps.thread", pipeline.spawn_refusal(status, "reviewer", reply) or "")

    def test_gate_a_waits_for_the_thread(self) -> None:
        status = pipeline.load_status(CASE)
        with contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
            pipeline.enter(status, "plan_review", argparse.Namespace(again=False, ci_log=None, reason=None))
        self.assertIn("planner has not answered", error.getvalue())

    def test_a_reply_is_counted_and_gets_its_own_file(self) -> None:
        self.planner_returns(minute=2)
        fields = dict(case=CASE, role="reviewer", mode="reply", resume=None, after=None, asker=None, candidate=None)
        with (
            mock.patch.object(pipeline, "session_tokens", return_value=0),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            pipeline.cmd_spawn(argparse.Namespace(**fields))
        self.assertIn(f"Write your output to: {self.case / 'review' / '02-reply.md'}", output.getvalue())
        self.assertIn(str(self.case / "review" / "01-plan.md"), output.getvalue())
        self.assertEqual(pipeline.load_status(CASE)["rounds"]["thread"], 1)


CODE_CASE = "20261222-code-thread"


class CodeThreadTest(unittest.TestCase):
    """The roles answer what each code reviewer keeps open, and the reviewer replies on the answers and the changes."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        home = temporary / "home"
        paths = {"HOME": home, "CASES": home / "cases", "CHECKOUTS": home / "checkouts", "BUDGET": home / "budget"}
        for name, value in paths.items():
            patcher = mock.patch.object(pipeline, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name, result in {"claim": False, "session_tokens": 0, "stopped_midway": False}.items():
            stub = mock.patch.object(pipeline, name, return_value=result)
            stub.start()
            self.addCleanup(stub.stop)
        self.case, self.checkout = home / "cases" / CODE_CASE, home / "checkouts" / CODE_CASE
        (self.case / "review").mkdir(parents=True)
        self.checkout.mkdir(parents=True)
        subprocess.run(["git", "init", "--quiet", str(self.checkout)], check=True)
        base = self.commit("base.py", "base")
        self.reviewed = self.commit("fix.py", "the fix")
        status = {
            "schema": 3,
            "id": CODE_CASE,
            "state": "implementing",
            "mode": "auto",
            "verdict": "full",
            "iteration": 1,
            "branch": "user/code-thread",
            "base_sha": base,
            "rounds": {**dict.fromkeys(pipeline.ROUNDS, 0), "review": 1},
            "approvals": {},
            "agents": {},
        }
        (self.case / "status.json").write_text(json.dumps(status))
        (self.case / "run.jsonl").write_text("")
        (self.case / "issue.md").write_text("# Issue\n")
        self.event(0, event="advance", target="reviewing")
        self.review("02-diff.md", "Must-address: 1   Respond-or-justify: 0   Optional: 0\n", minute=1)
        self.review("03-outside.md", "Must-address: 0   Respond-or-justify: 1   Optional: 0\n", minute=1)
        self.event(1, event="return", role="reviewer", agent="diff-1")
        self.event(1, event="return", role="outside-reviewer", agent="outside-1")

    def commit(self, name: str, message: str) -> str:
        (self.checkout / name).write_text(f"{message}\n")
        subprocess.run(["git", "-C", str(self.checkout), "add", "-A"], check=True)
        identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "-C", str(self.checkout), *identity, "commit", "--quiet", "-m", message], check=True)
        return pipeline.git(self.checkout, "rev-parse", "HEAD")

    def event(self, minute: int, **fields: str) -> None:
        moment = datetime.datetime.fromtimestamp(START + minute * 60, datetime.timezone.utc)
        with (self.case / "run.jsonl").open("a") as stream:
            stream.write(json.dumps({"time": moment.isoformat(), **fields}) + "\n")

    def review(self, name: str, text: str, minute: int, head: str = "") -> Path:
        """A review or reply file, and the spawn that wrote it on commit `head`."""
        path = self.case / "review" / name
        path.write_text(f"# Review, case {CODE_CASE}\n\n{text}")
        os.utime(path, (START + minute * 60, START + minute * 60))
        role = "outside-reviewer" if "outside" in name else "reviewer"
        self.event(minute, event="spawn", role=role, head=head or self.reviewed, output=str(path))
        return path

    def step(self) -> str:
        return pipeline.code_thread_step(pipeline.load_status(CODE_CASE))

    def test_the_roles_answer_first(self) -> None:
        step = self.step()
        self.assertIn("the roles have not answered 02-diff.md, which keeps 1 findings open", step)
        self.assertIn("03-outside.md, which keeps 1", step)

    def test_then_both_reviewers_reply(self) -> None:
        self.event(2, event="return", role="implementer")
        step = self.step()
        self.assertIn("reviewer --mode reply --resume diff-1", step)
        self.assertIn("outside-reviewer --resume outside-1", step)

    def test_a_plan_reviewer_of_the_same_round_is_not_continued_for_the_diff(self) -> None:
        self.event(2, event="spawn", role="reviewer", mode="plan", output=str(self.case / "review" / "04-plan.md"))
        self.event(2, event="return", role="reviewer", agent="plan-1")
        self.event(3, event="return", role="implementer")
        self.assertIn("reviewer --mode reply --resume diff-1", self.step())

    def test_replies_that_close_everything_on_the_seen_commit_end_the_threads(self) -> None:
        self.event(2, event="return", role="implementer")
        self.review("04-diff-reply.md", "Open: 0\n\n- Wrong core: closed - fixed\n", minute=3)
        self.review("05-outside-reply.md", "Open: 0\n\n- Missing test: closed - added\n", minute=3)
        self.assertEqual(self.step(), "")

    def test_guided_mode_leaves_unanswered_findings_to_the_developer(self) -> None:
        status = pipeline.load_status(CODE_CASE)
        status["mode"] = "guided"
        pipeline.save_status(status)
        self.assertEqual(self.step(), "")

    def test_a_change_after_the_last_reply_reopens_the_thread_also_at_the_cap(self) -> None:
        number = 4
        for round in range(pipeline.CONFIG["caps"]["thread"]):
            self.event(2 + 2 * round, event="return", role="implementer")
            for kind in ("diff", "outside"):
                self.review(f"{number:02d}-{kind}-reply.md", "Open: 1\n\n- Wrong core: open - no run\n", 3 + 2 * round)
                number += 1
        self.assertEqual(self.step(), "")
        self.assertIn("keeps 1 open", pipeline.code_thread_left_open(pipeline.load_status(CODE_CASE)))
        self.commit("docs.md", "app docs after the last reply")
        step = self.step()
        self.assertIn("reviewer --mode reply", step)
        self.assertIn("outside-reviewer --resume", step)

    def answered(self) -> None:
        self.commit("fix.py", "answer the outside review")
        (self.case / "impl-report.md").write_text(
            "# Implementation report\n\n## Answers to review findings\n"
            "- 03-outside.md, Missing test: fixed in abc1234\n"
            "- 02-diff.md, Wrong core: not changed because the design keeps it\n"
            "- 03-outside.md, Source: see https://example.atlassian.net/wiki/page\n"
        )
        self.event(2, event="return", role="implementer")

    def spawn_outside(self, resume: str | None) -> str:
        fields = dict(case=CODE_CASE, role="outside-reviewer", mode=None, resume=resume, after=None, asker=None)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            pipeline.cmd_spawn(argparse.Namespace(**fields, candidate=None))
        return output.getvalue()

    def test_an_outside_reply_reads_only_its_answers_and_the_changes(self) -> None:
        self.answered()
        prompt = self.spawn_outside(None)
        self.assertIn(f"Write your output to: {self.case / 'review' / '04-outside-reply.md'}", prompt)
        self.assertNotIn("02-diff.md", prompt)
        answers = (self.case / "review" / "06-answers.md").read_text()
        self.assertIn("Missing test: fixed", answers)
        self.assertNotIn("Wrong core", answers)
        self.assertNotIn("atlassian", answers)
        patch = (self.case / "review" / "05-diff.patch").read_text()
        self.assertIn("+answer the outside review", patch)
        self.assertNotIn("base.py", patch)
        spawn = json.loads((self.case / "run.jsonl").read_text().splitlines()[-1])
        self.assertEqual(spawn["head"], pipeline.git(self.checkout, "rev-parse", "HEAD"))

    def test_a_continued_reply_lists_only_its_own_files(self) -> None:
        self.answered()
        record = {"role": "outside-reviewer", "case": CODE_CASE, "tokens": 1000, "state": "ok"}
        with mock.patch.object(pipeline, "budget_record", return_value=record):
            message = self.spawn_outside("outside-1")
        self.assertIn("continue: outside-1", message)
        self.assertIn("06-answers.md", message)
        self.assertNotIn("02-diff.md", message)
        self.assertNotIn("impl-report.md", message)
        resumed = json.loads((self.case / "run.jsonl").read_text().splitlines()[-1])
        self.assertEqual(resumed["event"], "continue")
        self.assertEqual(resumed["output"], str(self.case / "review" / "04-outside-reply.md"))
        self.assertEqual(resumed["head"], pipeline.git(self.checkout, "rev-parse", "HEAD"))


if __name__ == "__main__":
    unittest.main()
