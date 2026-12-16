# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of the two candidate designs: two planners write one each, and the plan reviewer picks one.
Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

CASE = "20261216-candidates"


class CandidatesTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        home = temporary / "home"
        paths = {"HOME": home, "CASES": home / "cases", "CHECKOUTS": home / "checkouts", "BUDGET": home / "budget"}
        for name, value in paths.items():
            patcher = mock.patch.object(pipeline, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(pipeline, "claim", return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.case = home / "cases" / CASE
        (self.case / "findings").mkdir(parents=True)
        status = {
            "schema": 3,
            "id": CASE,
            "state": "planning",
            "mode": "auto",
            "verdict": "full",
            "iteration": 1,
            "rounds": dict.fromkeys(pipeline.ROUNDS, 0),
            "approvals": {},
            "agents": {},
            "candidates": {"pick": "", "findings": {"02-b-question.md": "b"}, "rounds": {"a": 0, "b": 0}},
        }
        (self.case / "status.json").write_text(json.dumps(status))
        (self.case / "run.jsonl").write_text("")
        for name in ("01-triage-question.md", "02-b-question.md"):
            (self.case / "findings" / name).write_text(f"# Finding: {name}\n\n## Answer\nYes.\n")
        for candidate in pipeline.CANDIDATES:
            (self.case / "candidates" / candidate).mkdir(parents=True)
            for name in ("design.md", "plan.md"):
                (self.case / "candidates" / candidate / name).write_text(f"# {name} of {candidate}\n")

    def run_command(self, function, **fields) -> str:
        """Run a command. A refusal comes back as its message, a success as what it printed."""
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            try:
                function(argparse.Namespace(case=CASE, **fields))
            except SystemExit:
                return "refused: " + error.getvalue()
        return output.getvalue()

    def review(self, pick_line: str) -> None:
        (self.case / "review").mkdir(exist_ok=True)
        (self.case / "review" / "01-plan.md").write_text(
            f"# Review: plan, case {CASE}\n\nTwo designs.\n\nMust-address: 0   Respond-or-justify: 0   Optional: 0\n"
            f"{pick_line}\nApproaches: different\nReason: it fixes the cause.\n"
        )

    def test_a_new_case_gets_two_candidates(self) -> None:
        status = pipeline.load_status(CASE)
        del status["candidates"]
        status["state"] = "issue_ready"
        with (
            mock.patch.object(pipeline, "approval_valid", return_value=True),
            mock.patch.dict(pipeline.CONFIG, {"plan_candidates": True}),
        ):
            pipeline.enter(status, "planning", argparse.Namespace(again=False, ci_log=None, reason=None))
        self.assertEqual(status["candidates"]["pick"], "")

    def test_each_planner_needs_its_candidate(self) -> None:
        status = pipeline.load_status(CASE)
        self.assertIn(
            "--candidate", pipeline.spawn_refusal(status, "planner", argparse.Namespace(candidate=None, resume=None))
        )
        self.assertIsNone(pipeline.spawn_refusal(status, "planner", argparse.Namespace(candidate="a", resume=None)))
        asked = argparse.Namespace(asker="planner", after=None, candidate=None)
        self.assertIn("--candidate", pipeline.spawn_refusal(status, "investigator", asked))

    def test_a_planner_sees_only_its_own_design_and_findings(self) -> None:
        self.assertIsNone(pipeline.guard_write("planner", self.case / "candidates" / "a" / "design.md"))
        self.assertIsNotNone(pipeline.guard_write("planner", self.case / "design.md"))
        allowed = ("candidates/a/plan.md", "findings/01-triage-question.md", "findings/INDEX-a.md", "issue.md")
        for name in allowed:
            with self.subTest(name=name):
                self.assertIsNone(pipeline.candidate_reason("planner", "a", self.case / name, write=False))
        closed = ("candidates/b/design.md", "findings/02-b-question.md", "findings/INDEX-b.md", "findings/INDEX.md")
        for name in closed:
            with self.subTest(name=name):
                self.assertIsNotNone(pipeline.candidate_reason("planner", "a", self.case / name, write=False))

    def test_a_planner_index_leaves_out_the_other_candidates_findings(self) -> None:
        index = Path(pipeline.findings_index(self.case, "a")[0])
        self.assertEqual(index.name, "INDEX-a.md")
        self.assertIn("01-triage-question.md", index.read_text())
        self.assertNotIn("02-b-question.md", index.read_text())

    def test_investigation_rounds_count_per_candidate(self) -> None:
        for _ in range(pipeline.CONFIG["caps"]["investigation"]):
            self.assertNotIn("refused", self.run_command(pipeline.cmd_count, name="investigation", candidate="a"))
        self.assertIn("refused", self.run_command(pipeline.cmd_count, name="investigation", candidate="a"))
        self.assertNotIn("refused", self.run_command(pipeline.cmd_count, name="investigation", candidate="b"))

    def test_the_review_must_name_a_pick(self) -> None:
        self.review("No pick here.")
        self.assertIn("names no pick", self.run_command(pipeline.cmd_pick))

    def test_the_pick_makes_its_design_the_cases(self) -> None:
        self.review("Pick: b")
        self.assertNotIn("refused", self.run_command(pipeline.cmd_pick))
        self.assertEqual((self.case / "design.md").read_text(), "# design.md of b\n")
        status = pipeline.load_status(CASE)
        self.assertEqual((status["candidates"]["pick"], status["candidates"]["approaches"]), ("b", "different"))
        self.assertIsNone(pipeline.guard_write("planner", self.case / "design.md"))
        self.assertIsNotNone(pipeline.guard_write("planner", self.case / "candidates" / "b" / "design.md"))
        self.assertIsNotNone(pipeline.candidate_reason("planner", "a", self.case / "design.md", write=True))
        self.assertIsNone(pipeline.candidate_reason("planner", "b", self.case / "design.md", write=True))
        self.assertIsNone(pipeline.candidate_reason("planner", "", self.case / "design.md", write=True))

    def test_the_guard_finds_a_planners_candidate_in_its_prompt(self) -> None:
        prompts = {"a": "Role: planner\nCandidate: a\nBrief: x", "": "Two candidate designs, a and b: review both"}
        for expected, prompt in prompts.items():
            with self.subTest(expected=expected):
                transcript = self.case / f"transcript-{expected or 'none'}.jsonl"
                transcript.write_text(json.dumps({"type": "user", "message": {"content": prompt}}) + "\n")
                self.assertEqual(pipeline.transcript_candidate(transcript), expected)

    def test_no_gate_before_the_pick(self) -> None:
        status = pipeline.load_status(CASE)
        with contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
            pipeline.enter(status, "plan_review", argparse.Namespace(again=False, ci_log=None, reason=None))
        self.assertIn("pick", error.getvalue())


if __name__ == "__main__":
    unittest.main()
