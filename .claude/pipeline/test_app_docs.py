# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of when the hardware run commits regenerated app docs.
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

CASE = "20261217-app-docs"
COMMAND = '"""\nUsage:\n  tensix [-l <loc>]\n\nExamples:\n  tensix    # Show the state\n"""\n'


class AppDocsTest(unittest.TestCase):
    """The hardware run commits the app docs sections of a command only when the branch changed the command's
    docstring, and never after the report."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        home = temporary / "home"
        for name, value in {"HOME": home, "CASES": home / "cases", "CHECKOUTS": home / "checkouts"}.items():
            patcher = mock.patch.object(pipeline, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.case, self.checkout = home / "cases" / CASE, home / "checkouts" / CASE
        self.case.mkdir(parents=True)
        (self.checkout / "ttexalens" / "cli_commands").mkdir(parents=True)
        (self.checkout / "docs").mkdir()
        self.command = self.checkout / "ttexalens" / "cli_commands" / "dump-tensix-state.py"
        self.command.write_text(COMMAND + "def run():\n    return 1\n")
        (self.checkout / pipeline.APP_DOCS).write_text("# App docs\n")
        self.git("init", "--quiet")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "base")
        self.status = {
            "schema": 3,
            "id": CASE,
            "state": "implementing",
            "mode": "auto",
            "rounds": dict.fromkeys(pipeline.ROUNDS, 0),
            "base_sha": self.git("rev-parse", "HEAD"),
        }
        (self.case / "status.json").write_text(json.dumps(self.status))
        (self.case / "run.jsonl").write_text("")
        log = self.case / "docs.log"
        log.write_text(
            "PIPELINE: docs dump-tensix-state\nstarted\nPIPELINE: docs exit 0 dump-tensix-state\n"
            "## tensix\nOutput:\n```\nregisters\n```\nPIPELINE: docs end dump-tensix-state\n"
        )
        self.result = {"state": "passed", "log": str(log), "commands": {"dump-tensix-state": {"ok": True}}}

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=self.checkout,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def commit_docs(self) -> str:
        """commit_app_docs with the splice, pre-commit and the mirror replaced: what it reports."""
        original = pipeline.run_cmd

        def run_cmd(cmd, *args, **kwargs):
            if cmd[1:3] == ["-m", "pre_commit"]:
                return subprocess.CompletedProcess(cmd, 0, "", "")
            return original(cmd, *args, **kwargs)

        with (
            mock.patch.object(pipeline, "app_docs_spliced", side_effect=lambda _, current, __: current + "new\n"),
            mock.patch.object(pipeline, "run_cmd", side_effect=run_cmd),
            mock.patch.object(pipeline, "mirror", return_value=""),
        ):
            return pipeline.commit_app_docs(self.status, self.checkout, self.result)

    def test_a_command_whose_docstring_did_not_change_keeps_its_docs(self) -> None:
        self.command.write_text(COMMAND + "def run():\n    return 2\n")
        self.assertIn("left as they are", self.commit_docs())
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "1")

    def test_no_app_docs_commit_after_the_report(self) -> None:
        self.command.write_text(COMMAND.replace("Show the state", "Show the merged state"))
        self.status["state"] = "report_ready"
        (self.case / "status.json").write_text(json.dumps(self.status))
        self.assertIn("not committed", self.commit_docs())
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "1")

    def test_a_changed_docstring_regenerates_the_docs(self) -> None:
        self.command.write_text(COMMAND.replace("Show the state", "Show the merged state"))
        self.assertIn("committed", self.commit_docs())
        self.assertEqual(self.git("log", "-1", "--format=%s"), "Regenerate app docs for dump-tensix-state")
        self.assertEqual(self.status["app_docs"]["commands"], ["dump-tensix-state"])


if __name__ == "__main__":
    unittest.main()
