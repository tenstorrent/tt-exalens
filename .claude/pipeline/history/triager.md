# History of .claude/agents/triager.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-16: by the developer: cut to the rules a capable model would not follow unasked, after research on instruction files (Gloaguen et al., IFScale); "Why:" lines move to this file. The reasons the file gave: "Can the condition the report needs ...": a bug that no supported system can reach changes what the fix should be.
- 2026-12-14: the reasons for the history question and the supported-system question no longer tell one batch's and one issue's story.
- 2026-12-11: the triager asks only about history up to the base commit.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-09: a bug report's questions ask whether the condition the report needs occurs on a supported system, and none asks about tests.
- 2026-12-09: in auto mode the triager still asks its round of questions; only the developer does not answer. Why: a triager read "nobody answers" as "no questions" and rejected a real bug with no findings (case 20261209-get-constant-returns-true-3).
- 2026-11-26: the issue is taken as it was filed after triage; nobody shapes it.
- 2026-11-19: initial version.

## Cases behind the rules

- "Why: a triager asked four questions on mocking or simulating a device for tests and none on whether the reported kind of device exists; the planner and the reviewer found ...": 20261209-iss1302, PR #1335
- "The investigator sees the history up to the base commit only ...": replays/batch-20261211-aca-drafts.md (all three triagers asked whether a later commit or an open pull request fixed the bug)
