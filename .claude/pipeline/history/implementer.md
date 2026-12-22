# History of .claude/agents/implementer.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-22: by the developer: the reviewer replies to each answer, so an answer is one line per finding that starts with its review file and title; the outside reviewer sees only the lines that name its files. To keep the file's size, cut "`make docs`" from the opening paragraph (the App docs paragraph says it) and "Another implementer continues from `impl-report.md`".
- 2026-12-17: by the developer: code carries no comments, and docstrings only where AGENTS.md requires them; reasons, decisions and sources go into the pull request (Question/Decision bullets, the design's "Hardware facts"). Rule 4 says so, also for a finding that asks for a comment or a source. To keep the file's size, cut: the comment and public-text clause of rule 6 (rule 6 now names code, docstrings and commit messages), the sentence on the Wormhole failures file (the Hardware paragraph covers it), and the lib-docs path. The Commands paragraph says the hardware run commits the docs of commands whose docstring changed.
- 2026-12-16: by the developer: a must-address finding names a concrete failing case or the hardware-safety rule it breaks, else it is respond-or-justify; only a change or evidence (a test, a run or a cited source) closes it, not a decision; one left open at the caps goes first in the report and the pull request under "Open findings". Cleanliness findings stay as they were: 110 of 384 findings were of that kind, and 77 of them led to a change. From 20261214-dump-lreg-content (#1088: packer 0 left busy, rated must-address four times, closed by a decision on reasoning alone) and research on self-correction without outside feedback (Huang et al.; Olausson et al.).
- 2026-12-16: by the developer: cut to the rules a capable model would not follow unasked, after research on instruction files (Gloaguen et al., IFScale); "Why:" lines move to this file. Removed: rule 8, merged into rule 2; rule 9 (constitution 5); the Must not lines on devices, pushing, the network and unverified checks (constitution 1, 2 and 8); the base-instructions paragraph shortened. Old rule 10 is now 8. The reasons the file gave: "Write no explanatory comments, and no ...": the developer removes narrating comments in review.
- 2026-12-15: by the developer: the rule that a command change gets one test through the runner in `test/app/test_umd_ttexalens.py` is removed; commands are tested under the general test rules, like other code. Why: the runner cannot start on Quasar or prepare device state, so the tests it forced ran only on Wormhole and Blackhole (20261215-issue-1280) or checked only that an option parsed (20261215-issue-1268); a blind review preferred tests that call the command's handler in the neighbouring test file.
- 2026-12-14: by the developer: commands may have tests: when the change touches what stays in a command, what it passes to the library or what it prints, one test runs it through the runner in `test/app/test_umd_ttexalens.py`; logic still goes into the library and is tested there.
- 2026-12-14: by the developer: rule 10 and a Diagnosis section in impl-report.md: evidence against the cause or behaviour the design builds on goes there, and the script sends it to the planner before the work goes on.
- 2026-12-14: the intro says it implements the design, starting from the plan's steps. Command logic goes into the library, where a test can reach it. The hardware run commits the app docs. The reason for the commit trailer went: the script enforces it.
- 2026-12-11: the plan is a starting point: the implementer reaches what each step must achieve, may take another way, function or file inside the design, and lists each departure under Deviations; only a change to the design is blocked.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-07: the commit command ends the message with the `Co-Authored-By` line as a second `-m`; `run commit` refuses a message without it.
- 2026-12-07: rebuilds with `run build` after a native or kernel change, then runs the plan's device-free checks.
- 2026-12-04: the orchestrator rebuilds the checkout after a native change; the developer no longer does.
- 2026-11-26: decisions are Question and Decision bullets in public terms; they reach the pull request.
- 2026-11-26: a blocker carries the options and a recommendation; auto-mode deviations are `**Decision:**` bullets.
- 2026-11-19: commands get no unit tests; their docstring examples are run on hardware like `make docs`.
- 2026-11-19: device tests run on hardware through the orchestrator; reads the failure excerpts; a HARDWARE: line asks for a run.
- 2026-11-19: auto mode: decide and record instead of returning blocked.
- 2026-11-17: runs on `opus`; reads `design.md`; answers review findings once; a context budget and `RESULT: partial`.
- 2026-11-16: initial version.

## Cases behind the rules

- "4. Write no comments ...": the developer's decision of 2026-12-17, after reading the comments of three branches; 20261216-issue-1282 (eight links at a fixed commit, added after a diff finding and an outside finding asked for sources in code) and 20261216-issue-1270 (the implementer declined a source comment under this rule and the diff review raised the conflict).
- "Why: one-line messages put commits without that line on the branch, where nothing can amend them": 20261204-get-constant-constexpr-flag, 20261207-get-constant-constexpr-flag-4
- "1. Reach what each step must achieve, in order ...": the developer's decision of 2026-12-11
- "## Answers to review findings ... One line per finding you received, starting with its review file and title" and "The reviewer replies to your answer" (replaced "Nobody checks your answer to a finding afterwards"): the developer's decision of 2026-12-22; 5 of the 8 cases of 2026-12-18 reached Gate B with commits no reviewer saw, all made after the one final outside review (caps.final_review): 20261218-regfile-srca-corrupts-dst (3 commits, +36/-32, among them saving Dst in LReg 4 and 5 when reading SrcA), 20261218-issue-1310 (+22/-10), 20261218-device-init-noc1-eth-retries (+20/-9), 20261218-issue-1276-test (+4/-13) and 20261218-issue-1278 (+7/-1).
