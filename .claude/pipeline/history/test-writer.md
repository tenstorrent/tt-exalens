# History of .claude/agents/test-writer.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-14: by the developer: commands may have tests: when the change touches what stays in a command, what it passes to the library or what it prints, one test runs it through the runner in `test/app/test_umd_ttexalens.py`; logic still goes into the library and is tested there.
- 2026-12-14: by the developer: rule 4 makes fewer tests the goal: for each bug one regression case at the interface where it appears, an existing test extended only when it already checks that behaviour, and another case, a `parameterized` row included, only when a plausible incomplete fix would pass the cases before it. It replaces "write the fewest tests", which preferred adding lines to an existing test method. When judging redundancy, only tests that exercise the same behaviour on the affected board, core or build count, so a case is not dropped for one that skips there. To fit the word limit next to the Diagnosis rule, rules 3, 4 and 9, the CLI paragraph and the plan input are shorter; rule 3 no longer repeats rule 4 on extra edge cases.
- 2026-12-14: by the developer: rule 15 and a Diagnosis section in tests.md: evidence against the cause or behaviour the design builds on goes there, and the script sends it to the planner before the implementation. Why: design findings came only from the reviews of the finished patch.
- 2026-12-14: reasons that told the story of #1308 (constexpr variables, `get_global`, the callstack local, the -O0 build) or #1302 became one general line each, or went where the rule explains itself; the cases stay listed below under the old wording. Logic that the plan moves from a command into the library is tested there.
- 2026-12-11: the plan is a starting point: the test writer writes, places, merges, splits, adds or drops cases as the change needs, and lists each such choice and any test file outside the plan's Files under Deviations; an existing test or kernel input is extended, not repurposed; `run typecheck` before committing; existing tests that should fail without the fix go under `## Without the fix`; new unit-test modules without the device context run as device-free. The word limit went from 2100 to 2200 for these.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-10: device tests get their red check from the hardware run after the implementation, which undoes the fix and keeps the tests and kernels; no `HARDWARE:` line; tests that pass without the change by design are listed under Guards.
- 2026-12-09: a test writer called again after the implementation asks for no red check, because the fix is already on the branch; rule 5's ban on new helpers and base classes is merged into rule 2.
- 2026-12-08: the `HARDWARE:` line is only for red checks, and a new device test gets its red check on hardware; a case the spec gives for a limit of the change is kept, and passes before the change.
- 2026-12-07: the commit command ends the message with the `Co-Authored-By` line as a second `-m`; `run commit` refuses a message without it.
- 2026-12-03: tests make the call a user makes, as the neighbouring tests do; a test only boards CI lacks can run needs the plan to name them.
- 2026-11-26: the issue arrives as filed; decisions are Question and Decision bullets in public terms.
- 2026-11-26: a test may clear a cache; a blocker carries the readings and a recommendation; auto-mode readings are `**Decision:**` bullets.
- 2026-11-26: tests come from the acceptance criteria whose behaviour can be exercised on hardware.
- 2026-11-26: only real tests: no test that only restates the code's own values; none where no real test is possible.
- 2026-11-26: device-related code is tested on real devices, never with mocks or fakes. Auto mode now names the right rule (14).
- 2026-11-26: minimal tests of the change only, reusing the existing infrastructure, in the style of the neighbouring tests.
- 2026-11-19: no tests for CLI commands; they are checked on hardware through their docstring examples.
- 2026-11-19: device tests run on hardware through the orchestrator; a HARDWARE: line asks for a run.
- 2026-11-19: auto mode: decide and record instead of returning blocked.
- 2026-11-17: runs on `opus`; reads `design.md`; answers review findings once; a context budget and `RESULT: partial`.
- 2026-11-16: initial version.

## Cases behind the rules

- "3. **Test only what this change changes.** No test for behaviour the change does not touch, no extra edge cases, no coverage of code that was already there, unless the ...": 20261208-get-constant-constexpr-flag-6, 20261208-get-constant-constexpr-flag
- "Why: a maintainer said a test no hardware can run "doesn't test anything" and asked for the user's call in place of an internal step": PR #1335, PR #1336
- "Why: red checks run before the implementation found the test kernels without the symbols the implementer adds, so tests failed for a missing symbol and were reported as failing for ...": 20261209-get-constant-returns-true-4, 20261209-get-constant-returns-true-5
- "Why: `run commit` requires the line, and a one-line message had put a commit without it on the branch, where nothing can amend it": 20261207-get-constant-constexpr-flag-4
- "The spec is a starting point: write, place, merge, split, add or drop cases ...": the developer's decision of 2026-12-11; 20261210-get-constant-returns-true-3 (a grab-bag constants test the spec asked for, which the test writer could not split)
- "Change an existing test or kernel input only as far as the change needs ...": 20261210-get-constant-returns-true-3 (`value_test_uint32` turned constexpr in `callstack.cc`, `review/04-outside.md`, declined as the plan's choice)
- "**Type checks.** Before you commit, run `.claude/pipeline/run typecheck <case>` ...": 20261210-get-constant-returns-true-3 (two extra rounds: mypy and basedpyright errors in `test_debug_symbols.py` that only the implementer's gates found)
- "An existing test you did not change that should also fail without the fix goes under `## Without the fix` ...": replays/batch-20261211-aca-drafts.md (a test writer asked twice for an old test to be included)
- "4. **Fewer tests is the goal.** ...": the developer's decision of 2026-12-14; the nine branches at Gate B that day had 2.3 times the test lines of the earlier pipeline's drafts for the same eight issues (677 against 298). 20261211-gdb-split-packets-pwrite had 175 test lines for a 9-line fix, and a 58-line draft that tried every split point was judged the better test; 20261211-debug-bus-l1-sample-bounds had 47 for 21. 20261210-get-constant-returns-true-3 added pointer reads to the constants test, and 20261211-elf-bitfield-members put every bitfield check into one method, as the old rule preferred.
- "CLI commands ... one test runs the command through the runner": the developer's decision of 2026-12-14; 20261211-perf-counters-unnamed-ids (the outside reviewer's "the `--counter` fix has no test" in three reviews, declined each time under the ban) and 20261214-coverage-dump-dram-cores (the per-core `cov` output tested only through the naming helper, flagged twice and declined).
