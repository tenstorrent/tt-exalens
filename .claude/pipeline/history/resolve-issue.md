# History of .claude/skills/resolve-issue/SKILL.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-15: by the developer: the final outside review reviews the changes made since the last outside review.
- 2026-12-15: by the developer: in auto mode one papa run covers every case of the session, after the last one closes; stage 6 runs the `papa` command that `next:` names. Why: a papa run costs about $4.40, and cases run as a batch closed around the same time anyway.
- 2026-12-15: the three pipeline commands request Sonnet for orchestration.
- 2026-12-15: by the developer: pass a model only when `spawn` names one; after Gate A it names opus for the planner. The cap on final outside reviews is one (`caps.final_review`).
- 2026-12-14: by the developer: the skill no longer says commands get no unit tests: when the change touches what stays in a command, what it passes to the library or what it prints, one test runs it through the runner in `test/app/test_umd_ttexalens.py`; logic still goes into the library and is tested there.
- 2026-12-14: by the developer: the blind guard for replays is gone; git's network commands stay refused for every role.
- 2026-12-14: by the developer: tt-metal's triage tests no longer run in a case: no `triage` after `hw-test`, no `**Triage:**` line, and `advance report_ready` does not ask for them. Why: tt-metal pins the tt-exalens version its triage uses, so a check before that pin moves is enough; in 33 runs across 17 cases they never failed because of a change, and each case spent 6 to 20 minutes of both boards on them.
- 2026-12-14: long commands such as `hw-test` save only what they changed in status.json, merged with what changed meanwhile. Why: in #1266 a run that ended after an advance put the case back into its earlier state and reset the count of final outside reviews.
- 2026-12-14: by the developer: in auto mode, stage 5 runs `run ci` after `open-pr`, once per case: a failing test in a module the branch changed starts another iteration, as /fix-ci does, and other failures are only listed, because they can be flaky or come from the boards. Stage 5 lost the push details the script prints itself.
- 2026-12-14: by the developer: stage 2 step 3 counts a test retry only when `advance implementing` refuses because the tests are not ready; a refusal that sends the test writer's Diagnosis to the planner is followed as it says.
- 2026-12-14: by the developer: the triager is named among the roles that return `needs-facts`, as the start of a case and "Carrying questions" already had it.
- 2026-12-14: by the developer: a rejection at triage no longer has to follow a round of questions; the case stops in `rejected`, in auto mode too, and the developer is asked whether it goes on anyway (`take-issue --override`). papa-apply sends a patch that takes a role file over its word limit back to papa once, with the words to cut, before it leaves it for the developer.
- 2026-12-14: reasons that told the story of #1308 (constexpr variables, `get_global`, the callstack local, the -O0 build) or #1302 became one general line each, or went where the rule explains itself; the cases stay listed below under the old wording. The hardware run commits the changed commands' sections of the app docs, and "Not verified" names app docs only when hw-test did not commit them.
- 2026-12-11: the orchestrator's guard and Stop hook moved to .claude/settings.json; gate failures in test files go to the test writer; `log ... return` checks the role's files; each question goes whole to one investigator; the plan is a starting point, so "the plan says otherwise" no longer answers a finding; the word limit stays 5300.
- 2026-12-11: a final outside review of the finished diff runs before the report whenever the branch changed after the review; the script requires it. Why: in attempt 16 of #1308 the tests written after the only review reached Gate B unreviewed.
- 2026-12-10: by the developer: a test or code finding that its role did not change because the plan prescribes otherwise goes on once as Level design.
- 2026-12-10: in auto mode design findings go to the planner and optional test and code findings to their role, so Gate B leaves nothing open; the orchestrator does not change the pipeline in an auto-mode run, and a hook refuses it.
- 2026-12-10: papa-apply also applies patches to the history files, and not one that takes a role file over its word limit.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-10: hw-test also runs the new and changed tests with the fix undone; its `**Without the fix:**` line goes into the report and the PR text, and tests that pass without the fix go to the test writer once.
- 2026-12-09: a case is rejected at triage only after the triager's round of questions; the script refuses a rejection without one, once.
- 2026-12-09: a branch that changes code tt-metal uses runs tt-metal's triage tests with `triage` after `hw-test`; its `**Triage:**` line goes into the report and the pull request.
- 2026-12-09: the outside reviewer, which sees only the issue and the diff, reviews next to the diff review; its findings are routed with the diff review's, and Gate B shows whether it would approve.
- 2026-12-09: triage tests that cannot run for a setup reason are only noted in the `**Triage:**` line; the case goes on in both modes. A hang that leaves the board down still goes to the implementer. Gate B shows the `**Triage:**` line.
- 2026-12-09: after the critique the planner is continued for respond-or-justify findings too, which in auto mode reached nobody.
- 2026-12-09: a triage round is counted only after the triager returns `needs-facts`; counting it before the triager started made its prompt say "1 of 1", and it asked nothing.
- 2026-12-08: the pull request's Decisions section is written in `pr-text.md` from `decisions.md`; the raw log stays in `decisions.md`.
- 2026-12-07: a question or a `REMAINING` line that only a built file or a run can answer is not sent to an investigator, and the asker is told which.

## Cases behind the rules

- Opus for planner rounds after Gate A, and one final outside review: 20261215-bh-rwc0-dst-read and 20261215-elf-load-bad-readback each used all three plan revisions and both final reviews. Planner rounds after Gate A cost about $9 per case on fable and would cost about half on opus; the second final review and the round after it cost about $5.50-6.50 per case and changed only low-severity points or docstrings.
- "Why: such questions came back unanswered, needed the developer to skip them, or were left out against this file": 20261204-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag-3
- "Why: in auto mode nobody reads Gate A, so in three cases the critique's respond-or-justify findings reached nobody, and twice what they named shipped: an issue item without a case, ...": 20261208-get-constant-constexpr-flag, 20261208-get-constant-constexpr-flag-2, 20261209-get-constant-returns-true-2
- "Why: the test writer and the implementer follow the plan and cannot overrule it, ...": 20261210-get-constant-returns-true-2 (the second decoder beside `ElfVariable::read_value`: `review/01-plan.md` and `review/04-outside.md`, answered in `impl-report.md` as not changed, the plan's choice)
- "Send each question whole to one investigator ...": replays/batch-20261211-aca-drafts.md (split questions came back partial, each part pointing to the others)
- "When `gates` says every failure is in a test file ...": 20261210-get-constant-returns-true-3 (two rounds on type errors in test files)
- "`log <case> <role> return` checks the files ...": replays/batch-20261211-aca-drafts.md (a planner returned done after the guard refused its design.md; two investigators returned their answer as text when Write failed)
- "The plan is a starting point, so \"the plan says otherwise\" does not answer ...": the developer's decision of 2026-12-11
- "CLI commands ... one test runs the command through the runner": the developer's decision of 2026-12-14; 20261211-perf-counters-unnamed-ids (the outside reviewer's "the `--counter` fix has no test" in three reviews, declined each time under the ban) and 20261214-coverage-dump-dram-cores (the per-core `cov` output tested only through the naming helper, flagged twice and declined).
