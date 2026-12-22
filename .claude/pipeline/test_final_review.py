# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of a code reviewer's reply diff: the changes since its last look.
Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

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

CASE = "20261215-final-review"


class LastLookDiffTest(unittest.TestCase):
    """A reviewer's reply reads only the changes made since its last finished review or reply."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        home = temporary / "home"
        for name, value in {"HOME": home, "CASES": home / "cases", "CHECKOUTS": home / "checkouts"}.items():
            patcher = mock.patch.object(pipeline, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.case, self.checkout = home / "cases" / CASE, home / "checkouts" / CASE
        (self.case / "review").mkdir(parents=True)
        self.checkout.mkdir(parents=True)
        subprocess.run(["git", "init", "--quiet", str(self.checkout)], check=True)
        base = self.commit("base.py", "base")
        self.reviewed = self.commit("reviewed.py", "reviewed")
        self.commit("fixed.py", "fixed after the review")
        status = {"schema": 3, "id": CASE, "state": "implementing", "iteration": 1, "rounds": {}, "base_sha": base}
        (self.case / "status.json").write_text(json.dumps(status))
        self.review = self.case / "review" / "01-outside.md"
        self.review.write_text("# Review: outside\n\nWould approve: after changes.\n")
        self.spawned(self.reviewed, self.review)

    def commit(self, name: str, message: str) -> str:
        (self.checkout / name).write_text(f"{message}\n")
        subprocess.run(["git", "-C", str(self.checkout), "add", "-A"], check=True)
        identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "-C", str(self.checkout), *identity, "commit", "--quiet", "-m", message], check=True)
        return pipeline.git(self.checkout, "rev-parse", "HEAD")

    def spawned(self, head: str, output: Path) -> None:
        event = {"time": "2026-12-15T10:00:00+00:00", "event": "spawn", "role": "outside-reviewer"}
        with (self.case / "run.jsonl").open("a") as stream:
            stream.write(json.dumps({**event, "head": head, "output": str(output)}) + "\n")

    def test_the_patch_holds_only_the_changes_since_the_last_review(self) -> None:
        self.assertEqual(pipeline.last_look(CASE, "outside"), (self.reviewed, self.review))
        since = pipeline.changes_since(CASE, "outside")
        self.assertEqual(since, self.reviewed)
        patch = pipeline.write_diff(CASE, since).read_text()
        self.assertIn("fixed.py", patch)
        self.assertNotIn("reviewed.py", patch)
        self.assertNotIn("base.py", patch)
        self.assertIn("reviewed.py", pipeline.write_diff(CASE).read_text())

    def test_an_unfinished_review_does_not_count(self) -> None:
        unfinished = self.case / "review" / "02-outside.md"
        unfinished.touch()
        self.spawned(pipeline.git(self.checkout, "rev-parse", "HEAD"), unfinished)
        self.assertEqual(pipeline.last_look(CASE, "outside"), (self.reviewed, self.review))

    def test_a_reply_is_a_look_and_the_other_thread_is_not(self) -> None:
        head = pipeline.git(self.checkout, "rev-parse", "HEAD")
        reply = self.case / "review" / "02-outside-reply.md"
        reply.write_text("# Reply\n\nOpen: 0\n")
        self.spawned(head, reply)
        other = self.case / "review" / "03-diff-reply.md"
        other.write_text("# Reply\n\nOpen: 0\n")
        self.spawned(self.reviewed, other)
        self.assertEqual(pipeline.last_look(CASE, "outside"), (head, reply))
        self.assertEqual(pipeline.last_look(CASE, "diff"), (self.reviewed, other))

    def test_a_review_of_the_head_or_of_another_history_gives_the_whole_diff(self) -> None:
        head = pipeline.git(self.checkout, "rev-parse", "HEAD")
        self.spawned(head, self.review)
        self.assertEqual(pipeline.changes_since(CASE, "outside"), "")
        self.spawned("0" * 40, self.review)
        self.assertEqual(pipeline.changes_since(CASE, "outside"), "")

    def test_an_app_docs_commit_is_a_change_the_reviewer_reads(self) -> None:
        reviewed = pipeline.git(self.checkout, "rev-parse", "HEAD")
        (self.checkout / "docs").mkdir()
        docs = self.commit(pipeline.APP_DOCS, "app docs")
        status = json.loads((self.case / "status.json").read_text())
        (self.case / "status.json").write_text(json.dumps({**status, "app_docs": {"head": docs}}))
        status = pipeline.load_status(CASE)
        self.assertFalse(pipeline.covers(status, self.checkout, reviewed, app_docs=False))
        self.assertTrue(pipeline.covers(status, self.checkout, reviewed))


if __name__ == "__main__":
    unittest.main()


class StatedDecisionsTest(unittest.TestCase):
    """The outside reviewer sees the sources the pull request states, since code carries none."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        patcher = mock.patch.object(pipeline, "CASES", temporary)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.case = temporary / CASE
        self.case.mkdir()
        self.status = {"id": CASE}
        (self.case / "status.json").write_text(json.dumps(self.status))

    def test_the_design_sources_reach_the_outside_reviewer(self) -> None:
        source = "- TMP_LO holds bits 0-15: https://example.com/ckernel_gpr_map.h#L34"
        (self.case / "design.md").write_text(f"# Design\n\n## API changes\nNone.\n\n## Hardware facts\n{source}\n")
        stated = pipeline.stated_decisions(self.status)
        self.assertIn("# Sources", stated)
        self.assertIn(source, stated)

    def test_nothing_to_state_writes_no_file(self) -> None:
        (self.case / "design.md").write_text("# Design\n\n## API changes\nNone.\n")
        self.assertEqual(pipeline.stated_decisions(self.status), "")
