# History of .claude/agents/planner.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-15: by the developer: rule 8 revises with Edit, and the guard refuses a Write that keeps at least half of design.md or plan.md. Why: planners wrote the two files in full 294 times in 29 runs, about 10 times each, which cost about $16 at the planner's output price; successive plan versions kept 60 to 100 percent of their words. The line saying nothing checks the draft before `advance plan_review` went, for the word limit.
- 2026-12-15: by the developer: planner rounds after the first Gate A approval run on opus (`revision_model` in pipeline.py); the first design up to Gate A stays on fable. The role file is unchanged.
- 2026-12-14: by the developer: commands may have tests: when the change touches what stays in a command, what it passes to the library or what it prints, one test runs it through the runner in `test/app/test_umd_ttexalens.py`; logic still goes into the library and is tested there.
- 2026-12-14: by the developer: the test spec makes fewer tests the goal: for each bug one regression case at the interface where it appears, and a further case only with the plausible incomplete fix it catches, named in the case. When judging redundancy, only tests that exercise the same behaviour on the affected board, core or build count, so a case is not dropped for one that skips there.
- 2026-12-14: by the developer: the planner answers the Diagnosis sections of tests.md and impl-report.md in both modes, as it answers design findings.
- 2026-12-14: reasons that told the story of #1308 (constexpr variables, `get_global`, the callstack local, the -O0 build) or #1302 became one general line each, or went where the rule explains itself; the cases stay listed below under the old wording. The test spec is one set of rules in three short paragraphs instead of one long one, and rule 7 is shorter. The intro no longer calls the plan binding. A fix to what a CLI command reads or computes goes into the library, where a test can reach it. The hardware run commits the changed commands' app docs.
- 2026-12-11: design.md has a Limits section: each condition under which a changed function keeps its old result, what a user gets, and why; the design limit went from 300 to 380 words for it. plan.md is a starting point: Files lists what is expected, Steps say what must hold rather than every line, and the test spec lists cases the test writer may depart from.
- 2026-12-10: in auto mode the planner answers the code review's design findings, which used to wait for the developer at Gate B.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-09: a limit is a condition that the step changing the result checks, and a limit case comes only with a case that fails before the change; when no case can fail before the change, the spec says "No test".
- 2026-12-09: the rule on existing inputs in another build now covers any condition the existing tests do not run under, and an input of the same kind replaces the list of scope, storage, type and build. Why: the wording followed one issue's case; the developer asked for the principle behind it.
- 2026-12-09: cases on existing inputs in another build add it as a parameter of the existing tests instead of copying them; Decisions answers the critique's respond-or-justify findings too.
- 2026-12-09: a case for an item of the issue uses an input like the one the issue names, and a step adds one no kernel has; `Hardware tests:` also names the test modules that reach a changed result through a caller.
- 2026-12-08: rule 7 keeps no caller on the behaviour the issue reports as wrong, and its first reason is shorter; each test case fails before the change, except one case for each limit of the design that no existing test guards.
- 2026-12-08: a step that changes a result carries each limit the design states for it as a condition; the sentence on architecture differences goes, AGENTS.md states it.
- 2026-12-08: rule 7 follows the new result from each call site the findings list, not from the caller's first condition; the test spec gives each changed result in "API changes" a case; a revision adds the steps and cases its additions need (rule 8).
- 2026-12-07: rule 7: a function whose result changes through a function it calls is changed too; each caller is followed branch by branch, and a changed one goes into "API changes", not into what the design leaves alone.
- 2026-12-07: the built-file rule moves into the question rules; cases on existing inputs in another build make the same calls with the existing values; the smallest change still gives the user's call the result the user expects; a missing kernel input is added by a step; no step or check names `make`.
- 2026-12-07: a fact only a built file or a run shows is an assumption with a check under Verification, not a question; a change that makes existing test inputs work in another build tests them there with the existing values.
- 2026-12-07: Verification names the device-free checks of the changed code on built files, with the values they must give.
- 2026-12-03: a case is the call a user makes with the result that user expects; a case only boards CI lacks can run names them, from a finding when only the issue or the code mentions them.
- 2026-12-03: the tt-metal usages are required for a change in name, signature or what a function returns or raises, anywhere outside `cli_commands/`, not only for a "public API change".
- 2026-11-26: the issue arrives as filed, with triage.md; decisions are Question and Decision bullets in public terms.
- 2026-11-26: a blocker is one crucial question with options and a recommendation; auto-mode decisions are `**Decision:**` bullets; tests may clear a cache.
- 2026-11-26: test cases come from the acceptance criteria whose behaviour can be exercised on hardware.
- 2026-11-26: every hardware fact the change sets cites its sources ("Hardware facts" in the design, all sources under Decisions); only real tests, or "No test".
- 2026-11-26: device-related cases run on real devices, never mocked.
- 2026-11-26: a minimal test spec: only the change, fewest cases, extend existing tests.
- 2026-11-19: no tests for CLI commands; a command is checked on hardware through its docstring examples (`Hardware commands:`).
- 2026-11-19: names the hardware tests and targets under Verification.
- 2026-11-19: auto mode: always `Verdict: full`, decide and record instead of returning blocked; write a draft plan.md before asking.
- 2026-11-17: runs on `fable`; writes a short `design.md` for the developer and a working `plan.md`; narrow questions; a context budget and `RESULT: partial`.
- 2026-11-16: initial version.

## Cases behind the rules

- "Logic that decides what a command reads, computes or reports belongs in the library or the hardware classes ...": 20261211-perf-counters-unnamed-ids (the fix stayed in the command with no test of it; a blind review in external-reviews/20261214-codex-blind-1278.md preferred the draft that moved it into the library). One case: the developer asked for the change on 2026-12-14.
- "Why: planners asked investigators for facts of a built ELF in three cases, the last after this rule was added": 20261204-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag-3
- "Why: a maintainer said a test no hardware can run "doesn't test anything" and asked for the user's call on the existing input in place of an internal step, and ...": PR #1335, PR #1336, 20261207-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag-3, 20261207-get-constant-constexpr-flag-4, 20261207-get-constant-constexpr-flag-2
- "Why for failing first and the limits: twice a plan gave a case that passes before the fix too, and a third plan, whose changed result no board reaches, gave ...": 20261208-get-constant-constexpr-flag-6, 20261208-get-constant-constexpr-flag, 20261209-iss1302
- "Why for the input: twice a plan tested the issue's constexpr local in a callstack on a global, which takes another branch, and once it gave the local no case; ...": 20261207-get-constant-constexpr-flag-4, 20261207-get-constant-constexpr-flag-2, 20261208-get-constant-constexpr-flag-2
- "Why for the parameter: twice a plan copied the constants test into a new class or method for the -O0 build where the existing test should have been parameterized over ...": 20261208-get-constant-constexpr-flag-2, 20261209-get-constant-returns-true-2
- "Why: three plans told the implementer to run `make`, which its role forbids": 20261204-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag-3
- "Why for the limits: twice the design limited the change to constexpr variables and the step's condition did not, so `get_constant` would have returned a mutable global's initial value": 20261204-get-constant-constexpr-flag, 20261208-get-constant-constexpr-flag-6
- "- **Verification.** `Tier` is `V1` if a device-free test exercises the new behaviour, otherwise `V0` (static checks only). Then two lines for the hardware run that the orchestrator makes on ...": 20261207-get-constant-constexpr-flag-4, 20261208-get-constant-constexpr-flag-2
- "Why: AGENTS.md asks for it, maintainers reject parallel mechanisms in review, and a maintainer rejected a fix that made the user's call raise where it should return the declared value": PR #1336, 20261207-get-constant-constexpr-flag-3
- "Why: in five cases the first design left out `get_global` or called it unchanged, though a finding listed its call site of the changed `get_constant_value()`, and a review asked for ...": PR #1336, 20261204-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag-3, 20261207-get-constant-constexpr-flag-4, 20261207-get-constant-constexpr-flag-2
- "Why for the behaviour the issue reports: a plan added a condition that kept `get_global`'s pointer branch reading the `DW_AT_const_expr` flag as a constant, which is the issue's misreading, though ...": PR #1336, 20261208-get-constant-constexpr-flag
- "Why: twice a revision put a changed result of `get_global` into "API changes" at the critique's request and gave it no case": 20261207-get-constant-constexpr-flag-3, 20261207-get-constant-constexpr-flag-2
- "## Limits ... why that is right for the user": 20261210-get-constant-returns-true (the limit to base types left `get_enum_value` returning None for enum-typed constexpr variables; the critique asked only for a test of it); 20261209-iss1302 (tests for a limit that could not fail)
- "**Steps.** Numbered, in execution order: the approach the implementer starts from ...": the developer's decision of 2026-12-11
- "Fewer tests is the goal: for each bug, one regression case ...": the developer's decision of 2026-12-14; the nine branches at Gate B that day had 2.3 times the test lines of the earlier pipeline's drafts for the same eight issues (677 against 298).
- "CLI commands ... one test runs the command through the runner": the developer's decision of 2026-12-14; 20261211-perf-counters-unnamed-ids (the outside reviewer's "the `--counter` fix has no test" in three reviews, declined each time under the ban) and 20261214-coverage-dump-dram-cores (the per-core `cov` output tested only through the naming helper, flagged twice and declined).
