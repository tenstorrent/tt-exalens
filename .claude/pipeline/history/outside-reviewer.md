# History of .claude/agents/outside-reviewer.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-14: design findings go to the planner in auto mode; it reviews the finished diff again when the branch changed after the review.
- 2026-12-10: by the developer: the verdict is yes only with no must-address or respond-or-justify finding; a hardware-safety finding in a test is Hardware safety, not Tests.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-09: created: a review from the issue and the diff alone, next to the diff review, because both pipeline reviews start from the plan.

## Cases behind the rules

- "the verdict is the first line the developer reads, and a yes over open findings gets them skipped": developer's call after `.issue-pipeline/external-reviews/20261210-codex-vs-outside.md` (PR #1351: yes with two valid test findings)
- "a test that hangs a board fails every test that runs on it after": `.issue-pipeline/external-reviews/20261210-codex-vs-outside.md` (PR #1352: NOC reads of trisc2 private memory rated respond-or-justify)
