# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of status saves that run while other commands change the case. Run:
python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

CASE = "20261214-some-case"


class StatusSaveTest(unittest.TestCase):
    """save_status writes what the saving command changed, over what other commands wrote meanwhile."""

    def setUp(self) -> None:
        self.home = tempfile.TemporaryDirectory()
        cases = Path(self.home.name) / "cases"
        patcher = mock.patch.object(pipeline, "CASES", cases)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.home.cleanup)
        rounds = dict.fromkeys(pipeline.ROUNDS, 0)
        rounds.update(review=1, hw_runs=3, final_review=0)
        self.path = cases / CASE / "status.json"
        self.path.parent.mkdir(parents=True)
        status = {
            "id": CASE,
            "state": "implementing",
            "rounds": rounds,
            "hardware": {"targets": {"wormhole": {"state": "unreachable"}, "blackhole": {"state": "busy"}}},
            "accepted": ["hardware: Wormhole not tested"],
        }
        self.path.write_text(json.dumps(status))

    def on_disk(self) -> dict[str, Any]:
        status: dict[str, Any] = json.loads(self.path.read_text())
        return status

    def test_long_command_keeps_advance_and_bump(self) -> None:
        triage = pipeline.load_status(CASE)
        orchestrator = pipeline.load_status(CASE)
        orchestrator["state"] = "testing"
        pipeline.bump(orchestrator, "final_review")
        pipeline.save_status(orchestrator)
        triage["metal_triage"] = {"line": "Blackhole p150: merge gate 176 passed"}
        pipeline.save_status(triage)
        status = self.on_disk()
        self.assertEqual(status["state"], "testing")
        self.assertEqual(status["rounds"]["final_review"], 1)
        self.assertEqual(status["metal_triage"], {"line": "Blackhole p150: merge gate 176 passed"})

    def test_second_save_keeps_changes_made_between_saves(self) -> None:
        hw_test = pipeline.load_status(CASE)
        pipeline.bump(hw_test, "hw_runs")
        pipeline.save_status(hw_test)
        other = pipeline.load_status(CASE)
        other["state"] = "testing"
        pipeline.save_status(other)
        hw_test["hardware"]["targets"]["blackhole"] = {"state": "passed"}
        pipeline.save_status(hw_test)
        status = self.on_disk()
        self.assertEqual(status["state"], "testing")
        self.assertEqual(status["rounds"]["hw_runs"], 4)
        self.assertEqual(status["hardware"]["targets"]["blackhole"], {"state": "passed"})

    def test_nested_changes_of_both_commands_are_kept(self) -> None:
        first = pipeline.load_status(CASE)
        second = pipeline.load_status(CASE)
        second["hardware"]["targets"]["wormhole"] = {"state": "passed"}
        pipeline.save_status(second)
        first["hardware"]["targets"]["blackhole"] = {"state": "passed"}
        pipeline.save_status(first)
        targets = self.on_disk()["hardware"]["targets"]
        self.assertEqual(targets, {"wormhole": {"state": "passed"}, "blackhole": {"state": "passed"}})

    def test_same_counter_keeps_the_higher_count(self) -> None:
        first = pipeline.load_status(CASE)
        second = pipeline.load_status(CASE)
        pipeline.bump(second, "fixes")
        pipeline.bump(second, "fixes")
        pipeline.save_status(second)
        pipeline.bump(first, "fixes")
        pipeline.save_status(first)
        self.assertEqual(self.on_disk()["rounds"]["fixes"], 2)

    def test_removal_and_conflict_take_the_saving_command(self) -> None:
        first = pipeline.load_status(CASE)
        second = pipeline.load_status(CASE)
        second["state"] = "reviewing"
        pipeline.save_status(second)
        first["state"] = "testing"
        del first["accepted"]
        pipeline.save_status(first)
        status = self.on_disk()
        self.assertEqual(status["state"], "testing")
        self.assertNotIn("accepted", status)

    def test_status_that_was_not_loaded_is_written_as_it_is(self) -> None:
        fresh = {"id": CASE, "state": "triage", "rounds": dict.fromkeys(pipeline.ROUNDS, 0)}
        pipeline.save_status(fresh)
        self.assertEqual(self.on_disk(), fresh)


class WrittenTest(unittest.TestCase):
    """written: an empty output file, which spawn creates, does not count as a finished critique."""

    def test_empty_review_does_not_count(self) -> None:
        case = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, case)
        (case / "review").mkdir()
        (case / "review" / "01-plan.md").touch()
        self.assertEqual(pipeline.written(case, "review/*-plan.md"), [])
        (case / "review" / "01-plan.md").write_text("# Review\n")
        self.assertEqual(len(pipeline.written(case, "review/*-plan.md")), 1)


if __name__ == "__main__":
    unittest.main()
