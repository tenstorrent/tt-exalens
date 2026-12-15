# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of papa-apply. Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

FIRST, SECOND = "20261214-first", "20261214-second"
LINE = "one two three four five"


def patch_text(target: str, new: str) -> str:
    return f"--- a/{target}\n+++ b/{target}\n@@ -1 +1 @@\n-{LINE}\n+{new}\n"


class PapaApplyTest(unittest.TestCase):
    """A papa run over several cases shares one proposals directory: papa-apply goes on from any of them."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        self.repo, home = temporary / "repo", temporary / "home"
        (self.repo / ".claude" / "agents").mkdir(parents=True)
        for role in ("planner", "reviewer"):
            (self.repo / ".claude" / "agents" / f"{role}.md").write_text(LINE + "\n")
        subprocess.run(["git", "init", "--quiet", str(self.repo)], check=True)
        places = {
            "REPO": self.repo,
            "HOME": home,
            "CASES": home / "cases",
            "CHECKOUTS": home / "checkouts",
            "PROPOSALS": home / "proposals",
            "BUDGET": home / "budget",
        }
        for name, value in places.items():
            patcher = mock.patch.object(pipeline, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        limits = {".claude/agents/planner.md": 20, ".claude/agents/reviewer.md": 8}
        limited = mock.patch.dict(pipeline.CONFIG, {"word_limits": limits})
        limited.start()
        self.addCleanup(limited.stop)
        self.proposals = home / "proposals" / "01-20261214"
        self.proposals.mkdir(parents=True)
        for case_id in (FIRST, SECOND):
            case = home / "cases" / case_id
            case.mkdir(parents=True)
            status = {
                "schema": 3,
                "id": case_id,
                "state": "closed",
                "mode": "auto",
                "verdict": "plan-only",
                "iteration": 1,
                "rounds": {},
                "approvals": {},
                "marks": {},
                "agents": {},
                "papa": {"proposals": str(self.proposals), "time": "2026-12-14T10:00:00+00:00"},
            }
            (case / "status.json").write_text(json.dumps(status))
            (case / "run.jsonl").write_text("")
        self.write_patch("01-planner.md.patch", "planner", f"{LINE} six seven")
        self.write_patch("02-reviewer.md.patch", "reviewer", f"{LINE} six seven eight nine ten")

    def write_patch(self, name: str, role: str, new: str) -> None:
        (self.proposals / name).write_text(patch_text(f".claude/agents/{role}.md", new))

    def apply(self, case_id: str) -> str:
        with contextlib.redirect_stdout(io.StringIO()) as output:
            pipeline.cmd_papa_apply(argparse.Namespace(case=case_id))
        return output.getvalue()

    def role_file(self, role: str) -> str:
        return (self.repo / ".claude" / "agents" / f"{role}.md").read_text().strip()

    def papa_cuts(self) -> int:
        lines = [line for case_id in (FIRST, SECOND) for line in pipeline.case_events(case_id)]
        return sum(1 for event in lines if event.get("event") == "papa-cut")

    def test_the_other_case_goes_on_with_the_cut(self) -> None:
        self.assertIn("sent back to papa", self.apply(FIRST))
        self.assertEqual(self.role_file("planner"), f"{LINE} six seven")
        self.assertEqual(self.role_file("reviewer"), LINE)
        step = pipeline.closing_step(pipeline.load_status(SECOND))
        self.assertIn("cut-words.md", step)
        self.assertIn(f"papa-apply {SECOND}", step)

        self.write_patch("02-reviewer.md.patch", "reviewer", f"{LINE} six seven")
        self.apply(SECOND)
        self.assertEqual(self.role_file("planner"), f"{LINE} six seven")
        self.assertEqual(self.role_file("reviewer"), f"{LINE} six seven")
        report = (self.proposals / "applied.md").read_text()
        applied, left = report.split("## Left for the developer")
        self.assertIn("01-planner.md.patch", applied)
        self.assertIn("02-reviewer.md.patch", applied)
        self.assertIn("None.", left)
        for case_id in (FIRST, SECOND):
            with self.subTest(case=case_id):
                self.assertTrue(pipeline.load_status(case_id)["papa"]["done"])
                self.assertEqual(pipeline.closing_step(pipeline.load_status(case_id)), "")

    def test_a_patch_goes_back_to_papa_once(self) -> None:
        self.apply(FIRST)
        self.write_patch("02-reviewer.md.patch", "reviewer", f"{LINE} six seven eight nine")
        output = self.apply(SECOND)
        self.assertNotIn("sent back to papa", output)
        self.assertEqual(self.papa_cuts(), 1)
        self.assertEqual(self.role_file("reviewer"), LINE)
        _, left = (self.proposals / "applied.md").read_text().split("## Left for the developer")
        self.assertIn("02-reviewer.md.patch: not applied", left)
        self.assertTrue(pipeline.load_status(FIRST)["papa"]["done"])


class PapaBatchTest(unittest.TestCase):
    """In auto mode papa runs once over the cases that one session drives, after the last of them closes."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        home = temporary / "home"
        for name, value in {"HOME": home, "CASES": home / "cases", "CHECKOUTS": home / "checkouts"}.items():
            patcher = mock.patch.object(pipeline, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def case(self, case_id: str, state: str, session: str = "s1", mode: str = "auto", **fields: Any) -> None:
        case = pipeline.CASES / case_id
        case.mkdir(parents=True)
        status = {
            "schema": 3,
            "id": case_id,
            "state": state,
            "mode": mode,
            "session": session,
            "verdict": "plan-only",
            "iteration": 1,
            "rounds": {},
            "approvals": {},
            "marks": {},
            "agents": {},
            **fields,
        }
        (case / "status.json").write_text(json.dumps(status))
        (case / "run.jsonl").write_text("")

    def step(self, case_id: str) -> str:
        return pipeline.closing_step(pipeline.load_status(case_id))

    def test_papa_waits_for_the_last_case_of_the_session(self) -> None:
        self.case("20261215-a", "closed")
        self.case("20261215-b", "implementing")
        self.case("20261215-c", "closed", session="s2")
        self.case("20261215-d", "abandoned")
        self.assertEqual(self.step("20261215-a"), "")
        self.assertIn("papa runs once", pipeline.next_step(pipeline.load_status("20261215-a")))

        status = pipeline.load_status("20261215-b")
        status["state"] = "closed"
        pipeline.save_status(status)
        for case_id in ("20261215-a", "20261215-b"):
            with self.subTest(case=case_id):
                step = self.step(case_id)
                self.assertIn(f"{pipeline.RUN} papa ", step)
                self.assertIn("20261215-a", step.split(",")[0])
                self.assertIn("20261215-b", step.split(",")[0])
                self.assertNotIn("20261215-c", step)
                self.assertNotIn("20261215-d", step)

    def test_a_pull_request_still_to_open_holds_the_batch(self) -> None:
        self.case("20261215-a", "closed")
        self.case("20261215-b", "closed", verdict="full", pr={"head": "abc", "pushed": None})
        self.assertEqual(self.step("20261215-a"), "")
        self.assertIn("open-pr 20261215-b", self.step("20261215-b"))

    def test_guided_mode_runs_papa_for_each_case(self) -> None:
        self.case("20261215-a", "closed", mode="guided")
        self.case("20261215-b", "implementing", mode="guided")
        self.assertIn(f"{pipeline.RUN} papa 20261215-a, start", self.step("20261215-a"))


if __name__ == "__main__":
    unittest.main()
