# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of a case's cost accounting. Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

CASE, SESSION = "20261215-cost", "11111111-2222-3333-4444-555555555555"


def response(request: str, model: str, minute: int) -> str:
    usage = {"input_tokens": 0, "output_tokens": 1000, "cache_read_input_tokens": 100000}
    message = {"id": request, "model": model, "usage": usage, "content": []}
    stamp = f"2026-12-15T10:{minute:02d}:00Z"
    return json.dumps({"type": "assistant", "requestId": request, "timestamp": stamp, "message": message})


class OrchestratorModelTest(unittest.TestCase):
    """`cost` shows which models the orchestrator ran on, so a session that left Sonnet shows up."""

    def test_the_orchestrator_cost_is_split_by_model(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        for patcher in (
            mock.patch.object(pipeline, "CASES", temporary / "cases"),
            mock.patch.object(pipeline, "BUDGET", temporary / "budget"),
            mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(temporary / "config")}),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        case = temporary / "cases" / CASE
        case.mkdir(parents=True)
        status = {"schema": 3, "id": CASE, "state": "planning", "iteration": 1, "session": SESSION, "rounds": {}}
        (case / "status.json").write_text(json.dumps(status))
        events = [{"event": "advance", "time": f"2026-12-15T10:{minute:02d}:00+00:00"} for minute in (0, 30)]
        (case / "run.jsonl").write_text("".join(json.dumps(event) + "\n" for event in events))
        transcript = temporary / "config" / "projects" / "repo" / f"{SESSION}.jsonl"
        transcript.parent.mkdir(parents=True)
        lines = [response("a", "claude-sonnet-5-5", 1), response("b", "claude-opus-5-5", 2)]
        transcript.write_text("\n".join(lines) + "\n")

        accounting = pipeline.case_accounting(pipeline.load_status(CASE))
        self.assertEqual(sorted(accounting["orchestrator_models"]), ["claude-opus-5-5", "claude-sonnet-5-5"])
        self.assertGreater(
            accounting["orchestrator_models"]["claude-opus-5-5"], accounting["orchestrator_models"]["claude-sonnet-5-5"]
        )


def at(day: int, hour: int, minute: int) -> float:
    return pipeline.parse_time(f"2026-12-{day:02d}T{hour:02d}:{minute:02d}:00+00:00") or 0.0


class StoppedAgentTest(unittest.TestCase):
    """An agent stopped with its session counts as running until its last transcript entry, not for three hours."""

    events = [
        (at(15, 15, 32), {"event": "spawn", "role": "planner"}),
        (at(16, 12, 11), {"event": "continue", "role": "planner"}),
        (at(16, 12, 22), {"event": "return", "role": "planner"}),
    ]

    def test_a_stopped_agent_runs_until_its_last_entry(self) -> None:
        activity = {"planner": [at(15, 15, 33), at(15, 15, 36), at(16, 12, 12), at(16, 12, 21)]}
        pauses = pipeline.event_pauses(self.events, pipeline.PAUSE_GAP, activity=activity)
        self.assertEqual(pauses, [(at(15, 15, 36), at(16, 12, 11))])

    def test_without_a_transcript_the_agent_runs_for_at_most_three_hours(self) -> None:
        pauses = pipeline.event_pauses(self.events, pipeline.PAUSE_GAP)
        self.assertEqual(pauses, [(at(15, 18, 32), at(16, 12, 11))])

    def test_an_agent_that_keeps_writing_entries_is_not_paused(self) -> None:
        events = [(at(15, 10, 0), {"event": "spawn", "role": "planner"})]
        activity = {"planner": [at(15, 10, minute) for minute in range(1, 40)]}
        self.assertEqual(pipeline.event_pauses(events, pipeline.PAUSE_GAP, at(15, 10, 40), activity), [])


if __name__ == "__main__":
    unittest.main()
