# History of .claude/agents/papa.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-16: by the developer: cut to the rules a capable model would not follow unasked, after research on instruction files (Gloaguen et al., IFScale); "Why:" lines move to this file. Guardrail 2 now says a patch that adds words removes as many, and names text that repeats AGENTS.md, the constitution or the review skill, or that a capable model follows unasked, as text to remove. Guardrail 3: a rule carries no reason in the role file; reason and case ids go to its history.
- 2026-12-15: Papa uses Opus independently of the orchestrator's model.
- 2026-12-10: reads the history files and writes changelog lines, dated with the date in its prompt, and case ids there; a patch that takes a role file over its word limit is not applied, and papa proposes removals too.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-11-26: runs at the end of every case; the script applies the role-file patches without a gate; decisions are evidence.
- 2026-11-17: a context budget and `RESULT: partial`; design deltas; auto-mode cases are not evidence.
- 2026-11-16: initial version.

## Cases behind the rules

None recorded.
