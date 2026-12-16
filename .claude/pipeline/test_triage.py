# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of the triage rejection guard. Run:
python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

CASE = "20261215-some-case"
TRIAGE = """# Triage: some issue

Verdict: bug-unconfirmed

## Reason
Only hardware shows it.

## To confirm
Run the report's script on a board.
"""


class TriageRejectionTest(unittest.TestCase):
    """advance rejected: a case is rejected only after the triager's round of questions, or its second run."""

    def setUp(self) -> None:
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        patcher = mock.patch.object(pipeline, "CASES", Path(home.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.case = Path(home.name) / CASE
        self.case.mkdir()
        (self.case / "triage.md").write_text(TRIAGE)
        self.status: Any = {"id": CASE, "state": "triage", "rounds": dict.fromkeys(pipeline.ROUNDS, 0)}
        (self.case / "status.json").write_text(json.dumps(self.status))
        self.runs(1)

    def runs(self, count: int) -> None:
        events = [{"event": "spawn" if n == 0 else "continue", "role": "triager"} for n in range(count)]
        (self.case / "run.jsonl").write_text("".join(json.dumps(event) + "\n" for event in events))

    def reject(self) -> None:
        pipeline.enter(self.status, "rejected", argparse.Namespace())

    def test_first_verdict_without_questions_is_refused(self) -> None:
        with self.assertRaises(SystemExit):
            self.reject()
        self.assertNotIn("triage", self.status)

    def test_verdict_after_a_round_of_questions_is_accepted(self) -> None:
        self.status["rounds"]["triage"] = 1
        self.reject()
        self.assertEqual(self.status["triage"]["verdict"], "bug-unconfirmed")

    def test_second_verdict_without_questions_is_accepted(self) -> None:
        self.runs(2)
        self.reject()
        self.assertEqual(self.status["triage"]["verdict"], "bug-unconfirmed")


if __name__ == "__main__":
    unittest.main()
