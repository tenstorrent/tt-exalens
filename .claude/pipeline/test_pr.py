# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of the assembled pull request. Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

CASE = "20261216-open-findings"
PR_TEXT = """# Fix the thing

## Open findings
- Packer 0 stays busy after the halt: `review/04-outside.md`.

## Changes
- `ttexalens/thing.py`: fixes the thing.

## Verification
Device-free tests passed.
"""


class PullRequestTest(unittest.TestCase):
    """Must-address findings left open come first in the pull request and do not count toward its word limit."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        patcher = mock.patch.object(pipeline, "CASES", temporary)
        patcher.start()
        self.addCleanup(patcher.stop)
        (temporary / CASE).mkdir()
        (temporary / CASE / "pr-text.md").write_text(PR_TEXT)

    def test_open_findings_come_first(self) -> None:
        with mock.patch.object(pipeline, "public_decisions", return_value=([], 0)):
            description = pipeline.pr_description({"id": CASE, "schema": 3})
        self.assertLess(description.index("## Open findings"), description.index("## Decisions"))
        self.assertIn("Packer 0 stays busy", description)
        self.assertNotIn("Packer 0", pipeline.pr_text_counted(PR_TEXT))


if __name__ == "__main__":
    unittest.main()
