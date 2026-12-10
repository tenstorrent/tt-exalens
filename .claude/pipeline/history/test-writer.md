# History of .claude/agents/test-writer.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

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
