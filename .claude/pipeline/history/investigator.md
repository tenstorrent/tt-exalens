# History of .claude/agents/investigator.md

The changelog of the file and the cases behind its rules. Papa reads this file and adds to it; the role does not read it.

## Changelog

- 2026-12-15: by the developer: tt-exalens pull requests, and issues but the case's own, are closed to every tool: the guard refuses a Glean read_document of one, and a PostToolUse hook withholds Glean search results that link one. The rule moved from the WebFetch item to its own line. Why: in #1298 an investigator quoted the draft pull request for the same issue from a Glean search snippet.
- 2026-12-15: by the developer: the web tool refuses tt-exalens pull requests and every tt-exalens issue but the case's own. Why: runs on issues with an earlier draft pull request are compared blind against that draft, and a role that reads the draft makes the comparison worthless.
- 2026-12-14: by the developer: public pages of Tenstorrent's GitHub repositories through WebFetch, limited by the guard. Why: the ISA documentation and other public sources outside the checkout and the tt-metal copy were out of reach.
- 2026-12-14: no check through api.github.com, which an investigator cannot reach: it says whether a source is public, or that it could not tell.
- 2026-12-10: the changelog and the case lists moved here from the role file, which has a word limit now (`word_limits` in config.json).
- 2026-12-07: what only a built file or a run can show goes under Unknown with its check, not under Remaining.
- 2026-12-04: the findings file is written also for a partial or blocked answer: whoever asked reads only the file.
- 2026-12-03: the tt-metal check covers a change in name, signature, or what a function returns or raises, anywhere outside `cli_commands/`, and searches all of tt-metal for the name.
- 2026-12-03: tt-metal is read from the pipeline's own copy, at the commit the case pinned.
- 2026-12-01: Glean through either MCP server name: `glean_default` or the claude.ai connector `claude_ai_Glean`.
- 2026-11-26: no shaper: the triager, the planner and the reviewer ask.
- 2026-11-26: hardware facts are cited where they are stated, with a permalink, and whether the source is public.
- 2026-11-19: auto mode: decide and record instead of returning blocked.
- 2026-11-17: runs on `sonnet`; narrow questions, a tool-call and context budget, findings limited to 1200 words, `RESULT: partial`.
- 2026-11-16: initial version.

## Cases behind the rules

None recorded.
