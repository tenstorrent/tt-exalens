# History of .claude/agents/reviewer.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-14: by the developer: a test of a command is no longer a finding: when the change touches what stays in a command, what it passes to the library or what it prints, one test runs it through the runner in `test/app/test_umd_ttexalens.py`; logic still goes into the library and is tested there.
- 2026-12-14: by the developer: the test question under Modes, for the spec and the diff: what wrong implementation would pass the other cases but fail this one. A case without an answer that protects the same contract as another is a finding asking to remove it, and a finding that asks for a case names the wrong implementation it catches. It replaces "the fewest cases" and "more tests than the change needs". When judging redundancy, only tests that exercise the same behaviour on the affected board, core or build count, so a case is not dropped for one that skips there. To stay within the word limit, the sentences on loading the skill, on findings being addressed once and on answered findings are shorter.
- 2026-12-14: reasons that told the story of #1308 (constexpr variables, `get_global`, the callstack local, the -O0 build) or #1302 became one general line each, or went where the rule explains itself; the cases stay listed below under the old wording. Plan item 4 and diff item 3 are shorter. A fix left in a CLI command, where no test reaches it, is a finding in both modes. Design findings in diff mode go to the planner in auto mode, and the outside reviewer sees the finished diff again.
- 2026-12-11: the plan critique checks that each limit under the design's Limits is right for the user, in place of asking for literal steps; the diff review checks the result against the issue and the design, and a test problem the spec asked for is Level test.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-09: plan item 4: a limit is a condition that the step changing the result checks, and a limit case comes only with a case that fails before the change; diff item 3: a problem in a test the spec asked for, or assertions that hold whatever the call returns, is a finding, never a nit.
- 2026-12-09: plan item 4 checks cases under any condition the existing tests do not run under, not only another build, and flags a design that gives a different result there, not only one that raises.
- 2026-12-09: runs on opus instead of sonnet, the developer's decision: the reviewer checks the planner's and the implementer's work and should not be weaker than they are.
- 2026-12-09: plan item 4 no longer says that the planner is continued only for must-address findings: the orchestrator now continues it for respond-or-justify findings too.
- 2026-12-09: plan item 4: an acceptance criterion or a changed result that can be exercised on hardware, without a case or with a case only on an input unlike the one the issue names, is a Design finding.
- 2026-12-08: plan item 3 flags a step that keeps a caller on the behaviour the issue reports as wrong; plan item 4 asks for a case just outside each limit no test guards, and diff item 3 accepts it; a `HARDWARE:` line names only test modules outside the plan's run.
- 2026-12-08: plan item 3 checks each limit the design states both ways, a step that covers less and a step whose condition lacks the limit; the call-site check becomes its own sentence.
- 2026-12-08: plan item 3 opens each call site the plan or the findings list, at its line, instead of following each caller branch by branch; diff item 3 asks for a test of each changed result in the design's API changes, also one `tests.md` lists under "Spec gaps".
- 2026-12-07: plan item 3 follows the new result of each changed function through every caller the plan or the findings name, branch by branch, first those the design leaves alone.
- 2026-12-07: plan item 4 checks that cases on existing inputs in another build are the same calls with the existing values; a design that makes such a call raise there is a Design finding.
- 2026-12-07: plan item 3 judges agreement by what the steps do: each stated limit is a condition in a step, and results changed through a changed function are in the design.
- 2026-12-03: plan mode checks that each case makes the user's call and expects the user's result, and that a case only boards CI lacks can run names them.
- 2026-12-03: plan item 6 checks the tt-metal usages for a change in name, signature or what a function returns or raises, anywhere outside `cli_commands/`.
- 2026-11-26: no issue mode: the issue is taken as it was filed, without a cold read.
- 2026-11-26: clearing a cache inside a test is fine; product code gets no helper for it.
- 2026-11-26: an acceptance criterion that can be exercised on hardware but has no test is a finding.
- 2026-11-26: a hardware fact without a source is a finding; so is a test that only restates the code's own values.
- 2026-11-26: a test that mocks or fakes a device is a finding.
- 2026-11-26: tests beyond the change, extra test infrastructure, or tests unlike their neighbours are findings.
- 2026-11-19: runs on `sonnet` (was `fable`), at the developer's request.
- 2026-11-19: a test for a CLI command is a finding; commands are tested through their docstring examples on hardware.
- 2026-11-19: diff mode may ask the orchestrator for a hardware run (HARDWARE: line).
- 2026-11-19: auto mode: decide and record instead of returning blocked.
- 2026-11-17: runs on `fable`; reviews `design.md` with `plan.md`; one review round per iteration; a context budget and `RESULT: partial`.
- 2026-11-16: initial version.

## Cases behind the rules

- "A fix to what a CLI command reads or computes that stays in the command ...": 20261211-perf-counters-unnamed-ids; the developer asked for the change on 2026-12-14.
- "Why: three critiques passed a design that left `get_global` alone or missed its pointer branch, though a finding listed the call site in that branch, and a review asked for ...": PR #1336, 20261204-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag-4, 20261207-get-constant-constexpr-flag-2, 20261208-get-constant-constexpr-flag
- "Why for the limits: two critiques found that a step covered fewer types than the design promised and missed that the same step lacked the design's limit to constexpr variables, ...": 20261204-get-constant-constexpr-flag, 20261208-get-constant-constexpr-flag-6
- "Why: a maintainer said a test no hardware can run "doesn't test anything" and asked for the user's call on the existing input in place of an internal step": PR #1335, PR #1336, 20261207-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag-3
- "Why for the limits: two plans gave the design's limit to constexpr variables no case, and neither critique asked for one; a third critique asked for cases that only showed ...": 20261208-get-constant-constexpr-flag-6, 20261208-get-constant-constexpr-flag, 20261209-iss1302
- "Why for the severity: three critiques saw that the issue's constexpr local in a callstack had no case, or only one on a global, and passed it or raised it ...": 20261207-get-constant-constexpr-flag-4, 20261207-get-constant-constexpr-flag-2, 20261208-get-constant-constexpr-flag-2
- "3. Tests against the plan's test spec: every specified case is present, tests behaviour, and skips where a board lacks the feature. These are findings, never nits, at Level test, ...": 20261207-get-constant-constexpr-flag-4, 20261207-get-constant-constexpr-flag-2
- "Why for the severity: twice a diff review put a problem in a test the plan had specified among the optional nits, a copied setup and assertions that hold whatever ...": 20261208-get-constant-constexpr-flag-2, 20261209-iss1302
- "Why: three diff reviews asked for a class decorated with `@parameterized_class`, which holds no tests, or for a method name composed for it, each in a module the case's own ...": 20261207-get-constant-constexpr-flag-2, 20261208-get-constant-constexpr-flag-6, 20261208-get-constant-constexpr-flag
- "5. Is each limit under the design's Limits right for the user? ...": 20261210-get-constant-returns-true (`review/01-plan.md` asked only for a test of the None result; `review/04-outside.md` asked whether it was intended)
- "1. The design is met ...": the developer's decision of 2026-12-11; 20261210-get-constant-returns-true-3 (a finding closed as the plan's choice)
- "**The test question.** ...": the developer's decision of 2026-12-14; the nine branches at Gate B that day had 2.3 times the test lines of the earlier pipeline's drafts for the same eight issues (677 against 298), the test writer ran 3 to 6 times in each of those cases, and reviews could ask for cases while nothing asked to remove one.
- "CLI commands ... one test runs the command through the runner": the developer's decision of 2026-12-14; 20261211-perf-counters-unnamed-ids (the outside reviewer's "the `--counter` fix has no test" in three reviews, declined each time under the ban) and 20261214-coverage-dump-dram-cores (the per-core `cov` output tested only through the naming helper, flagged twice and declined).
