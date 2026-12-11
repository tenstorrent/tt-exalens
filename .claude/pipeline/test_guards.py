# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of the pipeline's tool guards. Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline  # noqa: E402

REPO = pipeline.REPO
CHECKOUT = pipeline.CHECKOUTS / "20261211-some-case"
BLIND = {
    "text": "adjordjevic|djordjevic",
    "paths": ["/localdev/someone/tt-exalens", ".git", ".claude/pipeline/history", "~/.codex"],
    "glean_apps": ["confluence", "jira", "gdrive", "o365sharepoint", "notion"],
}


def bash(command: str) -> dict[str, Any]:
    return {"command": command}


class EditGuardTest(unittest.TestCase):
    """pipeline_edit: what an auto-mode orchestrator may not change."""

    allowed = [
        "for s in a b; do .claude/pipeline/run spawn c investigator --for planner --slug $s; done",
        "H=$(.claude/pipeline/run hash c plan) && .claude/pipeline/run approve c plan $H --by auto",
        "timeout 120 .claude/pipeline/run status c 2>&1 | head -40",
        "ISSUE_PIPELINE_RESERVATIONS=/x/r.json .claude/pipeline/run hw-test c",
        '.claude/pipeline/run log c implementer return --note "fixed: cp the stub into .claude/x"',
        "cat >> .issue-pipeline/replays/notes.md <<'EOF'\n- ran .claude/pipeline/run spawn c planner\n"
        "- sed -i s/a/b/ .claude/agents/planner.md would be wrong\nEOF",
        "cat .claude/agents/planner.md | head",
        "grep -n x .claude/pipeline/pipeline.py AGENTS.md",
        "git diff .claude/",
        f"git -C {CHECKOUT} commit -m x",
        "python3 -c \"import json; print(json.load(open('.issue-pipeline/cases/c/status.json'))['state'])\"",
        "python3 .claude/pipeline/pipeline.py status c",
        "cp .claude/agents/planner.md /tmp/planner.md",
        "sed -n 1,20p .claude/skills/resolve-issue/SKILL.md",
        "echo done > /tmp/x",
        "cd /tmp/elsewhere/.claude && sed -i s/a/b/ x.md",
    ]
    refused = [
        "sed -i s/a/b/ .claude/agents/planner.md",
        "perl -pi -e s/a/b/ .claude/agents/planner.md",
        "cat > .claude/agents/planner.md <<'EOF'\ntext\nEOF",
        "echo rule >> AGENTS.md",
        "python3 - <<'EOF'\nopen('.claude/pipeline/config.json', 'w').write('{}')\nEOF",
        "cp /tmp/planner.md .claude/agents/planner.md",
        "mv /tmp/x .github/skills/x.md",
        "rm .claude/pipeline/history/planner.md",
        "echo x | tee -a CLAUDE.md",
        "git checkout -- .claude/pipeline/pipeline.py",
        "git stash",
        f"git -C {REPO} commit -am x",
        "P=.claude/pipeline/pipeline.py; sed -i s/a/b/ $P",
        "bash -c 'echo x > .claude/agents/x.md'",
        ".claude/pipeline/run status c > .claude/pipeline/x.txt",
        "cd .claude/agents && sed -i s/a/b/ planner.md",
        "for f in planner reviewer; do sed -i s/a/b/ .claude/agents/$f.md; done",
        "timeout 60 sed -i s/a/b/ .claude/agents/planner.md",
        "X=$(sed -i s/a/b/ .claude/agents/planner.md)",
    ]

    def test_allowed_commands(self) -> None:
        for command in self.allowed:
            with self.subTest(command=command):
                self.assertEqual(pipeline.pipeline_edit("Bash", bash(command)), "")

    def test_refused_commands(self) -> None:
        for command in self.refused:
            with self.subTest(command=command):
                self.assertNotEqual(pipeline.pipeline_edit("Bash", bash(command)), "")

    def test_file_tools(self) -> None:
        self.assertTrue(pipeline.pipeline_edit("Edit", {"file_path": str(REPO / ".claude/agents/planner.md")}))
        self.assertTrue(pipeline.pipeline_edit("Write", {"file_path": "AGENTS.md"}))
        self.assertFalse(pipeline.pipeline_edit("Write", {"file_path": str(pipeline.CASES / "c" / "report.md")}))
        self.assertFalse(pipeline.pipeline_edit("Edit", {"file_path": "/tmp/wt/.claude/pipeline/pipeline.py"}))


class OrchestratorGuardTest(unittest.TestCase):
    def event(self, tool: str, tool_input: dict[str, Any]) -> dict[str, Any]:
        return {"tool_name": tool, "tool_input": tool_input, "session_id": "s1", "cwd": str(REPO)}

    def test_edit_refused_only_while_an_auto_case_runs(self) -> None:
        edit = self.event("Edit", {"file_path": str(REPO / ".claude/agents/planner.md")})
        with mock.patch.object(pipeline, "running_auto_cases", return_value=[{"id": "c"}]):
            self.assertIn("auto mode", pipeline.guard_orchestrator(edit) or "")
        with mock.patch.object(pipeline, "running_auto_cases", return_value=[]):
            self.assertIsNone(pipeline.guard_orchestrator(edit))

    def test_a_kept_gate_hands_the_session_back(self) -> None:
        waiting = {"id": "c", "state": "report_ready", "keep_gates": ["result"]}
        running = {"id": "d", "state": "implementing", "keep_gates": ["result"]}
        with mock.patch.object(pipeline, "auto_cases", return_value=[waiting, running]):
            self.assertEqual([status["id"] for status in pipeline.running_auto_cases("s1")], ["d"])

    def test_agents(self) -> None:
        with_model = {"subagent_type": "planner", "model": "sonnet", "prompt": "Role: planner\n"}
        self.assertIn("model", pipeline.guard_orchestrator(self.event("Agent", with_model)) or "")
        own_prompt = {"subagent_type": "planner", "prompt": "please plan"}
        self.assertIn("exactly the prompt", pipeline.guard_orchestrator(self.event("Agent", own_prompt)) or "")
        other = {"subagent_type": "Explore", "prompt": "find x"}
        self.assertIsNone(pipeline.guard_orchestrator(self.event("Agent", other)))

    def test_subagents_are_not_the_orchestrator(self) -> None:
        edit = self.event("Edit", {"file_path": str(REPO / ".claude/agents/planner.md")})
        with mock.patch.object(pipeline, "running_auto_cases", return_value=[{"id": "c"}]):
            self.assertIsNone(pipeline.guard_orchestrator({**edit, "agent_id": "a1"}))


@mock.patch.object(pipeline, "BLIND", BLIND)
class BlindGuardTest(unittest.TestCase):
    """guard_blind: what the roles may not see while config.json sets 'blind'."""

    refused = [
        ("Read", {"file_path": "/localdev/someone/tt-exalens/ttexalens/device.py"}),
        ("Read", {"file_path": str(REPO / ".claude/pipeline/history/planner.md")}),
        ("Grep", {"pattern": "x", "path": str(REPO / ".git")}),
        ("Glob", {"pattern": "/localdev/someone/tt-exalens/**/*.py"}),
        ("Bash", bash("git fetch origin")),
        ("Bash", bash(f"git -C {CHECKOUT} ls-remote origin")),
        ("Bash", bash(f"cd {REPO} && git log --oneline -5")),
        ("Bash", bash(f"git -C {REPO} log -5")),
        ("Bash", bash("cat ~/.codex/config.toml")),
        ("Bash", bash("grep -rn x /localdev/someone/tt-exalens/ttexalens")),
        ("mcp__claude_ai_Glean__search", {"query": "get_constant"}),
        ("mcp__claude_ai_Glean__search", {"query": "get_constant", "app": "github"}),
        ("mcp__claude_ai_Glean__code_search", {"query": "get_constant"}),
        ("mcp__glean_default__read_document", {"urls": ["https://github.com/tenstorrent/tt-exalens/pull/1"]}),
        ("mcp__claude_ai_Glean__search", {"query": "adjordjevic pull request", "app": "jira"}),
        ("Read", {"file_path": "/tmp/notes-by-Djordjevic.md"}),
    ]
    allowed = [
        ("Read", {"file_path": str(CHECKOUT / "ttexalens/device.py")}),
        ("Grep", {"pattern": "x", "path": str(CHECKOUT)}),
        ("Bash", bash(f"git -C {CHECKOUT} log --oneline -5 -- ttexalens/device.py")),
        ("Bash", bash(f"cd {CHECKOUT} && git blame -L 1,20 ttexalens/device.py")),
        ("mcp__claude_ai_Glean__search", {"query": "DWARF constexpr", "app": "confluence"}),
        ("mcp__glean_default__read_document", {"urls": ["https://example.atlassian.net/wiki/x"]}),
        ("Write", {"file_path": str(pipeline.CASES / "c" / "findings" / "01-x.md"), "content": "facts"}),
    ]

    def test_refused(self) -> None:
        for tool, tool_input in self.refused:
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assertIsNotNone(pipeline.guard_blind("investigator", tool, tool_input))

    def test_allowed(self) -> None:
        for tool, tool_input in self.allowed:
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assertIsNone(pipeline.guard_blind("investigator", tool, tool_input))

    def test_papa_sees_everything(self) -> None:
        for tool, tool_input in self.refused:
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assertIsNone(pipeline.guard_blind("papa", tool, tool_input))

    def test_off_without_config(self) -> None:
        with mock.patch.object(pipeline, "BLIND", {}):
            self.assertIsNone(pipeline.guard_blind("investigator", "Bash", bash("git fetch origin")))


if __name__ == "__main__":
    unittest.main()
