# SPDX-FileCopyrightText: © 2026 Tenstorrent AI ULC

# SPDX-License-Identifier: Apache-2.0
"""Tests of the pipeline's tool guards. Run: python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'"""

from __future__ import annotations

import argparse
import io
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

REPO = pipeline.REPO
CHECKOUT = pipeline.CHECKOUTS / "20261211-some-case"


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


class ModelChoiceTest(unittest.TestCase):
    """Planner rounds after Gate A run on opus; every other start uses the model in the role file."""

    def start(self, model: str | None, approvals: dict[str, Any]) -> str | None:
        status = {"id": "c1", "mode": "auto", "approvals": approvals}
        tool_input: dict[str, Any] = {"subagent_type": "planner", "prompt": "Role: planner\nCase: c1\n"}
        if model:
            tool_input["model"] = model
        event = {"tool_name": "Agent", "tool_input": tool_input, "session_id": "s1", "cwd": str(REPO)}
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / "c1").mkdir()
            (Path(home) / "c1" / "status.json").write_text("{}")
            (Path(home) / "t.jsonl").write_text("")
            event["transcript_path"] = str(Path(home) / "t.jsonl")
            with mock.patch.object(pipeline, "CASES", Path(home)), mock.patch.object(
                pipeline, "load_status", return_value=status
            ):
                return pipeline.guard_orchestrator(event)

    def test_revision_model(self) -> None:
        approved = {"id": "c1", "approvals": {"plan": {"hash": "x"}}}
        self.assertEqual(pipeline.revision_model(approved, "planner"), "opus")
        self.assertIsNone(pipeline.revision_model({"id": "c1", "approvals": {}}, "planner"))
        self.assertIsNone(pipeline.revision_model(approved, "implementer"))

    def test_before_gate_a_no_model(self) -> None:
        self.assertIsNone(self.start(None, {}))
        self.assertIn("do not pass a model", self.start("opus", {}) or "")

    def test_after_gate_a_opus(self) -> None:
        approved = {"plan": {"hash": "x"}}
        self.assertIsNone(self.start("opus", approved))
        self.assertIn("model: opus", self.start(None, approved) or "")
        self.assertIn("model: opus", self.start("fable", approved) or "")


class OutsideReviewerFilesTest(unittest.TestCase):
    def test_decisions_file_is_visible(self) -> None:
        review = pipeline.CASES / "20261215-some-case" / "review"
        self.assertIsNone(pipeline.guard_outside("outside-reviewer", review / "05-decisions.md"))
        self.assertIsNone(pipeline.guard_outside("outside-reviewer", review / "04-diff.patch"))
        self.assertIsNotNone(pipeline.guard_outside("outside-reviewer", review.parent / "plan.md"))
        self.assertIsNotNone(pipeline.guard_outside("outside-reviewer", review.parent / "decisions.md"))

    def test_its_replies_and_answers_are_visible_and_the_other_thread_is_not(self) -> None:
        review = pipeline.CASES / "20261215-some-case" / "review"
        self.assertIsNone(pipeline.guard_outside("outside-reviewer", review / "07-outside-reply.md"))
        self.assertIsNone(pipeline.guard_outside("outside-reviewer", review / "09-answers.md"))
        self.assertIsNotNone(pipeline.guard_outside("outside-reviewer", review / "06-diff-reply.md"))
        self.assertIsNotNone(pipeline.guard_outside("outside-reviewer", review / "05-diff.md"))
        self.assertIsNotNone(pipeline.guard_outside("outside-reviewer", review.parent / "impl-report.md"))


class WebGuardTest(unittest.TestCase):
    """guard_web: the investigator reads only public pages of Tenstorrent's GitHub."""

    allowed = [
        "https://github.com/tenstorrent/tt-isa-documentation/blob/main/WormholeB0/TensixTile/README.md",
        "https://raw.githubusercontent.com/tenstorrent/tt-metal/0123abc/tt_metal/api/README.md",
        "https://github.com/Tenstorrent/tt-umd",
        "https://github.com/tenstorrent/tt-metal/pull/1#discussion_r1",
        "https://github.com/tenstorrent/tt-exalens/blob/main/README.md",
        "https://github.com/tenstorrent/tt-exalens/issues/42",
        "https://github.com/tenstorrent",
    ]
    refused = [
        "https://github.com/someone/tt-metal/blob/main/README.md",
        "https://github.com/tenstorrentx/tt-metal",
        "https://example.com/tenstorrent/x",
        "https://gist.github.com/tenstorrent/1",
        "http://github.com/tenstorrent/tt-metal",
        "https://github.com:8443/tenstorrent/tt-metal",
        "https://user@github.com/tenstorrent/tt-metal",
        "https://github.com/tenstorrent/tt-metal/search?q=get_constant",
        "https://raw.githubusercontent.com/tenstorrent/x/main/a.md?token=secret",
        "",
    ]

    other_attempts = [
        "https://github.com/tenstorrent/tt-exalens/pull/1341",
        "https://github.com/Tenstorrent/TT-Exalens/pull/1341/files",
        "https://github.com/tenstorrent/tt-exalens/pulls",
        "https://github.com/tenstorrent/tt-exalens/issues/43",
        "https://github.com/tenstorrent/tt-exalens/issues",
    ]

    def test_allowed(self) -> None:
        for url in self.allowed:
            with self.subTest(url=url):
                self.assertIsNone(pipeline.guard_web("investigator", url, "42"))

    def test_refused(self) -> None:
        for url in self.refused + self.other_attempts:
            with self.subTest(url=url):
                self.assertIsNotNone(pipeline.guard_web("investigator", url, "42"))

    def test_own_issue_needs_a_case(self) -> None:
        self.assertIsNotNone(pipeline.guard_web("investigator", "https://github.com/tenstorrent/tt-exalens/issues/42"))

    def test_only_the_investigator(self) -> None:
        for role in ("planner", "reviewer", "test-writer", "implementer", "triager"):
            with self.subTest(role=role):
                self.assertIsNotNone(pipeline.guard_web(role, self.allowed[0]))

    def run_guard(self, url: str) -> str:
        event = {"tool_name": "WebFetch", "tool_input": {"url": url, "prompt": "x"}}
        with (
            mock.patch.object(pipeline, "budget_update", return_value={}),
            mock.patch.object(pipeline, "budget_reason", return_value=None),
            mock.patch("sys.stdin", io.StringIO(json.dumps(event))),
            mock.patch("sys.stdout", new_callable=io.StringIO) as out,
            mock.patch("sys.stderr", new_callable=io.StringIO),
        ):
            pipeline.cmd_guard(argparse.Namespace(role="investigator"))
        return out.getvalue()

    def test_hook_allows_without_a_prompt(self) -> None:
        decision = json.loads(self.run_guard(self.allowed[0]))["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "allow")

    def test_hook_refuses(self) -> None:
        with self.assertRaises(SystemExit) as stop:
            self.run_guard(self.refused[0])
        self.assertEqual(stop.exception.code, 2)


SEARCH = (
    "# Search Results (2 found)\n\n---\n\n## 1. Fail ELF loading on a bad readback\n**Source:** github\n"
    "**Link:** https://github.com/tenstorrent/tt-exalens/pull/1350\n\n> Closes [#1298](https://github.com/tenstorrent/"
    "tt-exalens/issues/1298)\n\n---\n\n## 2. ELF loading ignores a bad readback\n"
    "**Link:** https://github.com/tenstorrent/tt-exalens/issues/1298\n\n> The loader logs and goes on.\n"
)
DOCUMENTS = (
    "documents[2]:\n  - datasource: github\n    title: Private memory Blackhole issues\n"
    '    url: "https://github.com/tenstorrent/tt-exalens/issues/902"\n  - datasource: confluence\n'
    '    title: Wormhole ETH L1 map\n    url: "https://tenstorrent.atlassian.net/wiki/x"\n'
)


class GleanGuardTest(unittest.TestCase):
    """The investigator reads no tt-exalens pull request, and no issue but the case's own, through Glean either."""

    def test_search_drops_only_the_closed_result(self) -> None:
        text, dropped = pipeline.glean_withheld(SEARCH, "1298")
        self.assertEqual(dropped, 1)
        self.assertNotIn("pull/1350", text)
        self.assertIn("ELF loading ignores a bad readback", text)

    def test_documents_drop_another_issue(self) -> None:
        text, dropped = pipeline.glean_withheld(DOCUMENTS, "1298")
        self.assertEqual(dropped, 1)
        self.assertNotIn("issues/902", text)
        self.assertIn("Wormhole ETH L1 map", text)

    def test_unknown_shape_is_dropped_whole(self) -> None:
        self.assertEqual(pipeline.glean_withheld("see https://github.com/tenstorrent/tt-exalens/pull/7", "1"), ("", 1))

    def test_clean_answer_passes(self) -> None:
        self.assertIsNone(pipeline.glean_output({"tool_response": [{"type": "text", "text": DOCUMENTS}]}, "902"))

    def run_hook(self, event: dict[str, Any]) -> tuple[str, mock.MagicMock]:
        cases = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, cases)
        (cases / "c1").mkdir()
        (cases / "c1" / "status.json").write_text("{}")
        with (
            mock.patch.object(pipeline, "CASES", cases),
            mock.patch.object(pipeline, "budget_update", return_value={"case": "c1"}) as counted,
            mock.patch.object(pipeline, "budget_reason", return_value=None),
            mock.patch.object(pipeline, "budget_record", return_value={"case": "c1"}),
            mock.patch.object(pipeline, "agent_transcript", return_value=None),
            mock.patch.object(pipeline, "load_status", return_value={}),
            mock.patch.object(pipeline, "issue_number", return_value="1298"),
            mock.patch("sys.stdin", io.StringIO(json.dumps(event))),
            mock.patch("sys.stdout", new_callable=io.StringIO) as out,
            mock.patch("sys.stderr", new_callable=io.StringIO),
        ):
            pipeline.cmd_guard(argparse.Namespace(role="investigator"))
        return out.getvalue(), counted

    def test_hook_replaces_the_search_result(self) -> None:
        event = {
            "hook_event_name": "PostToolUse",
            "tool_name": "mcp__claude_ai_Glean__search",
            "tool_input": {"query": "Error writing section"},
            "tool_response": [{"type": "text", "text": SEARCH}],
        }
        out, counted = self.run_hook(event)
        answer = json.loads(out)["hookSpecificOutput"]
        text = " ".join(block["text"] for block in answer["updatedMCPToolOutput"])
        self.assertNotIn("pull/1350", text)
        self.assertIn("withheld 1 result", text)
        counted.assert_not_called()

    def test_hook_refuses_reading_a_pull_request(self) -> None:
        for urls, refused in (
            (["https://github.com/tenstorrent/tt-exalens/issues/1298"], False),
            (
                [
                    "https://github.com/tenstorrent/tt-exalens/issues/1298",
                    "https://github.com/tenstorrent/tt-exalens/pull/1350",
                ],
                True,
            ),
        ):
            event = {"tool_name": "mcp__claude_ai_Glean__read_document", "tool_input": {"urls": urls}}
            with self.subTest(urls=urls):
                if refused:
                    with self.assertRaises(SystemExit):
                        self.run_hook(event)
                else:
                    self.assertEqual(self.run_hook(event)[0], "")


class GitNetworkTest(unittest.TestCase):
    """guard_bash: no role reaches another repository through git."""

    refused = [
        f"cd {CHECKOUT} && git fetch origin",
        f"cd {CHECKOUT} && git -c protocol.version=2 pull",
        f"cd {CHECKOUT} && git --no-pager ls-remote origin",
        f"cd {CHECKOUT} && git -C {CHECKOUT} submodule update --init",
        "git clone https://github.com/tenstorrent/tt-metal.git /tmp/m",
    ]
    allowed = [
        f"cd {CHECKOUT} && git log --grep fetch",
        f"cd {CHECKOUT} && git diff --stat",
    ]

    def test_refused(self) -> None:
        for role in ("test-writer", "implementer"):
            for command in self.refused:
                with self.subTest(role=role, command=command):
                    self.assertIn("network", pipeline.guard_bash(role, command) or "")

    def test_allowed(self) -> None:
        for command in self.allowed:
            with self.subTest(command=command):
                self.assertNotIn("network", pipeline.guard_bash("implementer", command) or "")

    def test_investigator(self) -> None:
        self.assertIsNotNone(pipeline.guard_bash("investigator", f"git -C {pipeline.TT_METAL} fetch origin"))


class PlannerRewriteTest(unittest.TestCase):
    """The planner revises design.md and plan.md with Edit, not with a Write of the whole file."""

    def setUp(self) -> None:
        temporary = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temporary)
        patcher = mock.patch.object(pipeline, "CASES", temporary / "cases")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.plan = temporary / "cases" / "20261215-case" / "plan.md"
        self.plan.parent.mkdir(parents=True)
        self.old = " ".join(f"word{index}" for index in range(400))

    def reason(self, text: str, role: str = "planner", tool: str = "Write") -> str | None:
        return pipeline.rewrite_reason(role, tool, self.plan, text)

    def test_a_write_that_keeps_most_of_the_plan_is_refused(self) -> None:
        self.plan.write_text(self.old)
        self.assertIn("Edit", self.reason(self.old.replace("word7 ", "changed ") + " added") or "")

    def test_a_new_file_or_a_new_version_may_be_written(self) -> None:
        self.assertIsNone(self.reason(self.old))
        self.plan.write_text("")
        self.assertIsNone(self.reason(self.old))
        self.plan.write_text(self.old)
        self.assertIsNone(self.reason(" ".join(f"new{index}" for index in range(400))))

    def test_only_the_planner_writes_are_checked(self) -> None:
        self.plan.write_text(self.old)
        self.assertIsNone(self.reason(self.old, tool="Edit"))
        self.assertIsNone(self.reason(self.old, role="test-writer"))


if __name__ == "__main__":
    unittest.main()
