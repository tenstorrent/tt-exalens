# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of the route that sends a role's evidence against the design's diagnosis to the planner.
Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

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
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

CASE = "20261214-diagnosis"
EVIDENCE = "The address is already wrong before the call into UMD: `ttexalens/tt_exalens_lib.py:120`."


class DiagnosisTest(unittest.TestCase):
    """A test writer or an implementer that finds the design's diagnosis wrong reaches the planner before the work
    goes on, once for each finding."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        home = temporary / "home"
        for name, value in {"HOME": home, "CASES": home / "cases", "CHECKOUTS": home / "checkouts"}.items():
            patcher = mock.patch.object(pipeline, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.case, checkout = home / "cases" / CASE, home / "checkouts" / CASE
        self.case.mkdir(parents=True)
        checkout.mkdir(parents=True)
        subprocess.run(["git", "init", "--quiet", str(checkout)], check=True)
        subprocess.run(
            ["git", "-C", str(checkout), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--quiet"]
            + ["--allow-empty", "-m", "base"],
            check=True,
        )
        (self.case / "design.md").write_text("# Design\n")
        status = {
            "schema": 3,
            "id": CASE,
            "state": "testing",
            "mode": "auto",
            "verdict": "full",
            "iteration": 1,
            "rounds": dict.fromkeys(pipeline.ROUNDS, 0),
            "approvals": {"plan": {"hash": pipeline.file_hash(self.case / "design.md")}},
            "marks": {"testing": pipeline.git(checkout, "rev-parse", "HEAD")},
            "agents": {},
        }
        (self.case / "status.json").write_text(json.dumps(status))
        (self.case / "run.jsonl").write_text("")

    def report(self, name: str, diagnosis: str) -> None:
        (self.case / name).write_text(f"# Report\n\n## Deviations\nNone.\n\n## Diagnosis\n{diagnosis}\n\n## Commits\n")

    def advance(self, target: str) -> str:
        """Enter the state as `advance` does. A refusal comes back as its message, a success as what it printed."""
        status = pipeline.load_status(CASE)
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            try:
                pipeline.enter(status, target, argparse.Namespace(again=False, ci_log=None, reason=None))
            except SystemExit:
                return "refused: " + error.getvalue()
        status["state"] = target
        pipeline.save_status(status)
        return output.getvalue()

    def set_state(self, state: str) -> None:
        status = pipeline.load_status(CASE)
        status["state"] = state
        pipeline.save_status(status)

    def test_the_planner_gets_the_evidence_before_the_implementation(self) -> None:
        self.report("tests.md", EVIDENCE)
        refusal = self.advance("implementing")
        self.assertIn("the test writer (tests.md)", refusal)
        self.assertIn(f"advance {CASE} planning", refusal)

        self.assertNotIn("refused", self.advance("planning"))
        status = pipeline.load_status(CASE)
        self.assertEqual(status["rounds"]["plan_revisions"], 1)
        self.assertIn("tests.md", status["diagnosis"])

        self.set_state("testing")
        self.assertNotIn("refused", self.advance("implementing"))

    def test_a_section_that_says_none_holds_no_evidence(self) -> None:
        self.report("tests.md", "None.")
        self.assertNotIn("refused", self.advance("implementing"))

    def test_new_evidence_goes_to_the_planner_again(self) -> None:
        self.report("tests.md", EVIDENCE)
        self.advance("planning")
        self.set_state("testing")
        self.report("tests.md", EVIDENCE + " The revised design still reads the register before the reset.")
        self.assertIn("refused", self.advance("implementing"))

    def test_after_the_last_revision_auto_mode_records_it(self) -> None:
        status = pipeline.load_status(CASE)
        status["rounds"]["plan_revisions"] = pipeline.CONFIG["caps"]["plan_revisions"]
        pipeline.save_status(status)
        self.report("tests.md", EVIDENCE)
        self.assertIn("accepted", self.advance("implementing"))
        accepted = pipeline.load_status(CASE)["accepted"]
        self.assertEqual(len(accepted), 1)
        self.assertIn("test writer", accepted[0])

    def test_the_implementer_evidence_reaches_the_planner_before_the_review(self) -> None:
        self.set_state("implementing")
        self.report("tests.md", "None")
        self.report("impl-report.md", EVIDENCE)
        refusal = self.advance("reviewing")
        self.assertIn("the implementer (impl-report.md)", refusal)
        self.assertIn(f"advance {CASE} implementing, the implementer", refusal)


if __name__ == "__main__":
    unittest.main()
