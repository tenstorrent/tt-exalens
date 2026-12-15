# History of .claude/agents/outside-reviewer.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-15: by the developer: a final review reads only the changes made since the last finished outside review, with that review, instead of the whole diff again; it does not repeat findings the changes leave alone. The auto mode paragraph got shorter for the word limit. Why: 10 of 17 cases since 12-10 ran 2 to 5 final reviews, 24 in all, about $36 and 2.5 hours, each reading the whole diff again.
- 2026-12-15: by the developer: the task prompt may name a decisions file, the decisions the pull request states with their reasons. The reviewer judges each: when its reason holds it does not raise the question again; when it does not, the finding says what the reason misses. The introduction and the budget, Level and auto-mode paragraphs are shorter, to stay within the word limit.
- 2026-12-14: by the developer: a test every CI board skips is fine when the issue's problem exists only on hardware CI lacks, as the planner and the test writer allow. The introduction and the note on findings being addressed once are shorter, to stay within the word limit.
- 2026-12-14: by the developer: item 3 asks of each case what wrong implementation would pass the other cases but fail it; a case without an answer that protects the same contract as another is a finding asking to remove it, and a finding that asks for a case names the wrong implementation it catches. When judging redundancy, only tests that exercise the same behaviour on the affected board, core or build count, so a case is not dropped for one that skips there. To stay within the word limit, the introduction and the sentence on loading the skill are shorter.
- 2026-12-14: design findings go to the planner in auto mode; it reviews the finished diff again when the branch changed after the review.
- 2026-12-10: by the developer: the verdict is yes only with no must-address or respond-or-justify finding; a hardware-safety finding in a test is Hardware safety, not Tests.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-09: created: a review from the issue and the diff alone, next to the diff review, because both pipeline reviews start from the plan.

## Cases behind the rules

- "re-asking an answered question costs a planner round and changes nothing": 20261215-bh-rwc0-dst-read asked whether tt-metal reads `rwc0_dst` in three outside reviews, and 20261215-elf-load-bad-readback asked about tt-metal callers and the Wormhole Ethernet opt-out again after the planner had decided them; each repeat sent the case back to the planner. The developer asked that the reviewer judge the decisions, not accept them.
- "the verdict is the first line the developer reads, and a yes over open findings gets them skipped": developer's call after `.issue-pipeline/external-reviews/20261210-codex-vs-outside.md` (PR #1351: yes with two valid test findings)
- "a test that hangs a board fails every test that runs on it after": `.issue-pipeline/external-reviews/20261210-codex-vs-outside.md` (PR #1352: NOC reads of trisc2 private memory rated respond-or-justify)
- "Fewer tests is the goal: for each case ...": the developer's decision of 2026-12-14; the nine branches at Gate B that day had 2.3 times the test lines of the earlier pipeline's drafts for the same eight issues (677 against 298).
- "unless the issue's problem exists only on hardware CI lacks": the developer's decision of 2026-12-14, from a review of the role files; no case had hit the conflict yet.
