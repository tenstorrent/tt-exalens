# Issue pipeline

A set of Claude Code agents that take a tt-exalens GitHub issue, as it was filed, to a reviewed branch and a draft pull request. The only thing published is that pull request: the agents never push, and the orchestrator opens it at the end with `run open-pr`. No agent touches a device; only the orchestrator runs tests, on machines you have reserved. You approve the design and the result. If you switch a case to auto mode, the script takes those approvals for you, and every question it would have asked you becomes a decision that you review afterwards.

## Using it

Start a new Claude Code session in the repository, so that the agent files are loaded. Then:

| Command | What it does |
|---|---|
| `/resolve-issue <issue link, issue file or case>` | Triages a GitHub issue and takes it as it was filed, investigates, designs (Gate A), writes tests, implements, reviews once, runs the tests on your reserved hardware, reports (Gate B), opens a draft pull request, and applies papa's updates to the role files |
| `/fix-ci <case> <log file>` | Another round after you pushed and CI failed |
| `/papa [case ...]` | Changes the agent files from closed cases; `papa-apply` applies those for the role files |

At a gate the session shows a document and its hash and waits. You edit the file or give feedback, and you approve with `approve <hash>`. If you edit the file, the hash changes, so an approval always names the version you read.

`.claude/pipeline/run status` lists the cases. `.claude/pipeline/run status <case>` shows where one stands and what comes next. `/resolve-issue --resume <case>` continues after an interruption.

## What you read

The documents written for you are short, and the script refuses them over their limits (`limits` in `config.json`).

| Document | Gate | What it says | Limit |
|---|---|---|---|
| `design.md` | A | What the change achieves, the API it changes, the modules and classes it adds, the sources of the hardware facts it changes | 300 words, not counting "Hardware facts" |
| `report.md` | B | What changed, how it was verified, what the review found | 400 words |
| `decisions.md` | | Every question the run answered itself, with the decision and the file it came from | |
| `pr-description.md` | | The pull request: `Closes #<issue>`, the decisions a reviewer needs, the changes, the sources, the verification | |

`issue.md` is the issue as it was filed, unchanged. The working detail is in `plan.md` (files, steps, test spec), which you do not have to read. The design cannot change afterwards without a new Gate A. The plan is the roles' starting point: the test writer and the implementer may depart from it inside the design, and list each departure under Deviations in their reports.

**Two candidate designs.** For a new case two planners each write a design and a plan, in `candidates/a/` and `candidates/b/`: one to the brief "the smallest change that meets the issue", the other to "the fix a maintainer would design for the cause, even if it is larger". Each asks its own investigators and sees only its own findings; an investigator reuses an answer the other planner's investigators already found. The plan reviewer critiques both and picks the one that would be better once its findings are fixed, and says whether the two took the same approach; `run pick <case>` makes that one the case's `design.md` and `plan.md`, and its planner answers the critique (see "The thread" below). Only that design reaches Gate A, with the reviewer's reason and a link to the other. `plan_candidates` in `config.json` turns it off. Two planners write different designs only when their briefs lead apart; the Approaches line in each pick shows how often they do.

**The thread.** The plan review is answered the way a pull request review is. The planner answers each must-address and respond-or-justify finding under the plan's Decisions, one line per finding. The same reviewer, continued with `spawn <case> reviewer --mode reply`, reads the answers and the changed design and writes `review/<n>-reply.md`: an `Open: <n>` line, and for each finding closed (the change fixes it, or the answer convinced it) or open (with what would close it). A must-address finding closes only by a change or evidence. A finding on the other candidate counts when it holds for the picked design. While a reply keeps findings open, the planner answers again and the reviewer replies again. `advance plan_review` refuses until the thread is closed or has had `caps.thread` replies (3); what is still open then is shown at Gate A, and a must-address finding goes under "Open findings" in the report and the pull request. The code review has threads of its own, under "Review" below.

## The result: a branch and a draft pull request

The work lands on a local branch `<user>/<name>` in your repository.

- `<user>` is the part of your git e-mail address before the `@`, or `branch_user` in `config.json`.
- `<name>` is the name you give (`/resolve-issue <link> on branch <name>`). Without one, the script makes a name from the issue title. A number is added if the name is taken.

The branch holds only code. (`branch_docs` in `config.json` can put the issue, the design and the PR description on it again.)

Agents work in a separate clone, never in your working tree. After every commit the script updates the branch in your repository with `git fetch`, which moves only that branch. If you have the branch checked out, or changed your copy, it leaves your copy alone and `status` prints the command to take the commits yourself. At the end, `run open-pr <case>` pushes the branch, never with force, and opens a draft pull request with `pr-description.md` when `GH_TOKEN` or `GITHUB_TOKEN` is set. Without a token it prints a link to the filled-in form, where you pick "Create draft pull request". The `pr` settings in `config.json` name the remote, the base branch and whether the pull request is a draft.

In auto mode, `run ci <case>` then waits for the pull request's first CI run and reads its job logs, which needs the token. A failing test in a module the branch changed starts another iteration with the CI report in `ci/`, as `/fix-ci` does. Other failures, such as a test the branch did not change, a flaky board or a failed build, are only listed in that report and in the `**CI:**` line for you. CI is watched once per case; `ci` in `config.json` sets how often it asks GitHub and how long it waits, or turns it off.

The pull request always has the same structure: `Closes #<issue>`; Decisions, each with the question the run would have asked you and the decision it took with its reason; Changes; Sources, only when there are any, such as the links behind a hardware fact; Verification.

## Review

There is one review round per iteration: implementation, then two reviews. The reviewer checks the diff against the design and the plan, and the outside reviewer sees only the issue, the diff and the decisions and sources the pull request states, as a maintainer does, and judges those decisions rather than asking them again, so a premise the plan got wrong does not pass both (`outside_review` in `config.json` turns it off).

Each review is then a thread, answered the way a pull request review is. The test writer, the implementer or the planner answers each finding, one line per finding that starts with its review file and title. The same reviewer, continued with `spawn <case> reviewer --mode reply` or `spawn <case> outside-reviewer`, reads the answers and only the changes made since its last look, and writes `review/<n>-diff-reply.md` or `review/<n>-outside-reply.md`: an `Open: <n>` line, each finding closed or open, and new findings on those changes only. The outside reviewer gets only the answers that name its own review files (`review/<n>-answers.md`), never the roles' reports or the other review. While a reply keeps findings open, the roles answer again and the reviewer replies again, up to `caps.thread` replies per reviewer. Each reviewer has the last word: when the branch changed after its last look, the app docs the hardware run commits and the fixes after a failed hardware run included, it replies on those changes, also after the cap. `advance report_ready` refuses until every reviewer has seen the current commit, so no change reaches you unreviewed.

The report lists each finding as fixed, not changed and why, or still open. A must-address finding names a concrete failing case, and only a change or evidence (a test, a run or a cited source) closes it, not a decision; one still open at the caps is listed first in the report and the pull request. Otherwise nothing stays open in auto mode: a design finding goes back to the planner, which changes the design or records a decision, then the test writer and the implementer follow; an optional test or code finding goes to its role. The script refuses the report until the planner has answered. For another round, say "review again" at Gate B. The orchestrator never starts one on its own (`caps.review` in `config.json`).

**When the diagnosis is wrong.** The test writer or the implementer may find that the code or a test run contradicts the cause or behaviour the design builds on. They write the evidence under "Diagnosis" in `tests.md` or `impl-report.md`. The script then refuses `advance implementing`, `advance reviewing` and `advance report_ready` until the case has been back to the planner, which changes the design or records why it holds; Gate A follows, and the test writer and the implementer go on from the new design. That is cheaper than a design finding on a finished patch. Each finding goes to the planner once. After the design's last revision (`caps.plan_revisions`), auto mode lists it as an accepted failure and guided mode names it for you.

## Hardware runs

After the review round, the orchestrator runs the case's tests on your reservations with `.claude/pipeline/run hw-test <case>`. `.claude/pipeline/run hw-list` shows what it would use.

- **Machines.** `ird list` and `ird list-machines`, through `ssh yyz-ird` (`hardware.ird_host`), give your reservations and their architectures. It takes one Wormhole and one Blackhole reservation. When the change touches Quasar, it also takes the tensix reservation this session runs on. A change touches Quasar when a changed path or an added line names Quasar or Rocket, or when the plan lists `quasar`. Quasar runs on the emulator, or on the simulator when the emulator cannot run: no build, no answer from the submit host, or no connection within 15 minutes.
- **Tests.** The plan's `Hardware tests:` line, otherwise the device test modules the branch changes, with NOC0 and NOC1 on boards and NOC0 on Quasar. Before a run, each name is loaded in the case checkout: a `@parameterized_class` base, or a test named on it, runs as the classes generated from it, and a name that does not load or holds no tests is refused without using a run.
- **Commands.** For each command the branch changes (or the plan's `Hardware commands:` line names), the Wormhole run starts the app with every example in the command's docstring, through the docs generator as `make docs` does, with tables laid out for a terminal `docs_columns` wide (160) instead of the 80 columns `rich` assumes without one, and checks that each example produced output in the generated section. When every example ran, it puts the sections of the commands whose docstring the branch changed into `docs/ttexalens-app-docs.md`, runs pre-commit on the file and commits it, but never after the report. AGENTS.md regenerates a command's docs only when its docstring changes; a regeneration for any other change rewrites only the live device values its examples print. The checks of the commit before still count for it, since only generated docs changed.
- **Missing reservations.** A target without a reservation (or a tensix reservation on another host) is noted in the report line and skipped. Nobody is asked, in either mode.
- **When ird cannot see your reservations.** List them in a JSON file and set `ISSUE_PIPELINE_RESERVATIONS` to its path, for example under `env` in `.claude/settings.local.json`, so every session has it. `hw-test` and `hw-list` then read the file instead of running `ird list`. Each entry has `machine`, `ssh_port`, `arch` (`wormhole_b0` or `blackhole`), `board_types` (`nebula_x1`, `nebula_x2` or `p150`) and `ends`, an ISO 8601 time with its offset. A reservation that ends within `min_minutes_left` is skipped. Remove the setting when ird works again: the file does not follow your reservations.
- **Boards.** It sends the committed branch over ssh as a git bundle. It builds it in `/localdev/<user>/issue-pipeline` on the machine, with a venv of its own there.
- **Quasar.** It builds in `.issue-pipeline/hardware/local/` and uses the builds under `hardware.quasar.simulators`.
- **Safety.** It does not use a board that any process holds. It stops a hung test and resets the board with `tt-smi -r`, only when nothing holds it. It runs one emulator or simulator at a time: if one of yours is running, it waits 10 minutes, then gives up. It never reserves, extends or releases a machine, and never restarts a host.
- **Results.**
  - Logs and failure excerpts go to `hardware/` in the case. The last lines are a `**Hardware:**` line for the report, without machine names.
  - Failing tests go back to the implementer.
  - **Without the fix.** On Wormhole and Blackhole the same run first checks that the tests show the fix. It makes a temporary commit with every file outside `test/` and `riscv-src/` as it was at the base, ships it with the branch, builds it on the board and runs the new or changed test methods (found by comparing them with the base) with NOC0 (`hardware.red_nocs`). Then it builds and tests the case's commit as usual. A board that already has this result for the same tests and kernels skips it. The report gets a `**Without the fix:**` line, and `hardware/NN-without-fix.md` lists each method per board. A test that passes there does not show the fix: unless tests.md lists it under Guards, `advance report_ready` sends it to the test writer once (`caps.red`), then only lists it.
  - The case keeps the latest result of each target, with the commit it tested. A run that a role asks for, with other tests, does not count.
  - When a reserved machine cannot be used (busy, unreachable, the build failed there, the board hung), a guided run asks you to free or fix it; auto mode records it as an accepted failure.
  - `advance report_ready` wants every target the case needs run on the current commit, or noted as not reserved. In guided mode you can go on without a target: `hw-test <case> --target <target> --skip "<reason>"`, or without `--target` for all of them.

Up to 4 runs per iteration (`caps.hw_runs`). `--dry-run` finds and checks the machines without building. `--build-only` ships and builds without running tests. The settings are under `hardware` in `config.json`.

## Time and cost

When an issue is resolved (Gate B is approved, or `finish` closes it), the script records how long it took and what it cost, and adds a line to `.issue-pipeline/ledger.jsonl`. `.claude/pipeline/run ledger` lists every resolved issue with the totals, and `.claude/pipeline/run cost <case>` shows a running case so far.

- **Time.** From the first event of the iteration to its close, or to now while something runs. "Working" leaves out the pauses: gaps of ten minutes or more with no agent and no build or hardware run going on, such as waiting for you at a gate or while blocked. An agent that never logged its end, such as one stopped with its session, counts as running until the last entry in its transcript; a build or hardware run that never logged its end counts for at most three hours.
- **Cost.** The model requests in the transcripts of the case's agents, and of your session between its first and last event of the case, at the prices under `prices` in `config.json` (cache writes and reads included, each request counted once). This is exact for what the transcripts record.
- **Estimate.** Claude Code's own side calls (permission checks in auto mode, compaction, titles) are not in the transcripts. Once a session has saved its total (on exit or resume), the estimate scales each session's share by that session's ratio of the total to the recorded requests. Run each issue in its own session for the cleanest numbers.

## Guided mode and auto mode

The pipeline runs in guided mode by default: Gates A and B wait for you, and a stop asks you what to do. A stop comes only for a crucial question, after everything that does not depend on the answer is done: it names the options, what each costs and a recommendation, and the work continues with your answer.

Auto mode runs until the case is closed, its draft pull request is open and its first CI run read, and papa has run. Nobody is asked and nothing waits:

- **The verdict is always `full`.** Auto mode builds every issue, also one that only hardware can verify. The report says what was not verified.
- **Gates.** The script takes a gate when its checks pass, and records the approval as made by `auto`.
- **Decisions instead of questions.** Every crucial question that guided mode would ask you is answered with the recommendation and recorded as a `- **Question:** ... **Decision:** ...` bullet in the file of the role that decided. `decisions.md` lists them all, so you can review the decisions instead of the whole change. The pull request carries the ones a reviewer needs, which the orchestrator writes in `pr-text.md` from `decisions.md`.
- **No stops.** Every refusal of the script names what auto mode does instead. A role that cannot decide is told to decide and record its decision. Checks that still fail after three fixes (`caps.fixes`), a checkout that cannot be built, and an agent budget that is used up are listed in the report as accepted failures, and the run goes on. Once code is on the branch, `run finish <case>` closes the case with what exists.
- **Enforced by hooks.** While the case is open, or its pull request and papa's run are still to do, and no pipeline agent or command runs, a Stop hook in `.claude/settings.json` sends the session back to work with the next step, up to `auto_stop_limit` reminders without progress. Questions to you are refused.

Start it with `/resolve-issue <issue link> --auto`. For every new case, set `"mode": "auto"` in `config.json`. A gate you set to `"user"` under `gates` still waits for you. `--auto-b` keeps Gate B for one case (`run mode <case> auto --keep-gate result`): the run asks nothing, takes Gate A, writes the report and the pull request description, and waits for your approval at Gate B. While a session drives an auto-mode case, the orchestrator cannot change the pipeline itself (`.claude/`, `.github/`, `AGENTS.md`): it tells you what it needs.

Three things auto mode cannot take over: Claude Code's permission prompts (run the session in a permission mode that does not prompt), an API error that ends the turn (`/resolve-issue --resume <case>` continues), and an issue link that cannot be fetched. It does not reserve machines either: a target without a reservation is listed in the report as not tested.

## Who is who

| Role | File you edit | Runs as | Model | Tools |
|---|---|---|---|---|
| Orchestrator | the three pipeline skills in `.claude/skills/` | your session | `sonnet` on command turns | all of your session's tools |
| Triager | `.claude/agents/triager.md` | subagent | `sonnet` | read, write `triage.md` |
| Investigator | `.claude/agents/investigator.md` | subagent | `sonnet` | read, search, read-only git, Tenstorrent's public GitHub pages, Glean |
| Planner | `.claude/agents/planner.md` | subagent | `fable`; `opus` after Gate A | read, write `design.md` and `plan.md` |
| Reviewer | `.claude/agents/reviewer.md`, on top of `.github/skills/tt-exalens-review/SKILL.md` | subagent | `opus` | read, write its review |
| Outside reviewer | `.claude/agents/outside-reviewer.md`, on top of `.github/skills/tt-exalens-review/SKILL.md` | subagent | `opus` | read the issue, the diff and the code, write its review |
| Test writer | `.claude/agents/test-writer.md` | subagent | `opus` | read, search, edit `test/`, run checks |
| Implementer | `.claude/agents/implementer.md`, on top of `AGENTS.md` | subagent | `opus` | read, search, edit outside `test/`, run checks |
| Papa | `.claude/agents/papa.md` | subagent | `opus` | read, search, write proposals; `papa-apply` applies them |

Rules shared by all roles are in `CONSTITUTION.md` in this directory. To change how a role behaves, edit its file rather than its output. At the end of every case papa writes such edits from what you corrected and from the questions the roles had to answer themselves (in auto mode, one papa run covers all the cases a session drives, after the last of them closes), and `papa-apply` applies those for the role files under `.claude/agents/` and `.claude/skills/` without asking you. A patch for `AGENTS.md` or anything else waits for you in `.issue-pipeline/proposals/`.

Each role file's changelog and the cases behind its rules are in `history/` in this directory, one file per role and one for the `resolve-issue` skill. Papa reads and extends them; the roles never read them, so they cost no tokens in a run. Each role file has a word limit (`word_limits` in `config.json`), set at its size after the 2026-12-16 cut, and role files carry no `Why:` lines: the reasons are in `history/`. `papa-apply` does not apply a patch that takes a file over its limit, so a patch that adds words removes as many: it sends such a patch back to papa once, with the number of words to cut, and leaves it for you if it is still over.

**Triage.** An issue given by link is triaged before the pipeline takes it on. The triager decides from the issue and the investigator's findings: `feature` (also tasks, docs and investigations) and `bug-confirmed` go on, and `take-issue` copies the issue as it was filed into `issue.md`. `bug-unconfirmed` and `bug-fixed` stop the case in state `rejected`, in auto mode too, and `triage.md` says how to confirm the bug. A case is rejected only after the triager's round of questions to the investigator: `advance <case> rejected` refuses a rejection without one, once. The orchestrator then asks you whether the case goes on anyway; `take-issue <case> --override "<your words>"` takes it on. A bug counts as confirmed only when cited code at the base commit produces it: agents never run anything on hardware, so a bug only hardware can show stops as unconfirmed. `take-issue` refuses an issue from GitHub without a triage. `advance <case> triage` triages again.

**Facts.** Only the investigator searches the code, its history and Glean. Only the triager, the planner and the reviewer may ask it, and the orchestrator carries their questions. `run spawn` refuses any other requester. The planner and the reviewer have no search tools. The test writer and the implementer work in the code they change and report a missing fact as a gap in the plan.

**Glean.** The investigator uses Glean through `search`, `code_search` and `read_document` only, from the MCP server named `glean_default` or from the claude.ai Glean connector (`claude_ai_Glean`), whichever your session has. For a server with another name, add its `mcp__<name>__*` tools to the `tools` line and to the hook's `matcher` in `investigator.md`. Without Glean the investigator still works and says so in its findings.

**The web.** The investigator reads public pages of Tenstorrent's GitHub repositories with WebFetch. The guard allows only addresses under `https://github.com/tenstorrent/` and `https://raw.githubusercontent.com/tenstorrent/`, without a query string, and lets them through without a permission prompt. No role has other network access: `gh`, `curl`, `wget`, `ssh` and git's `fetch`, `pull`, `clone`, `ls-remote` and `submodule` are refused.

## Models

- **Subagents:** the `model:` line at the top of each file in `.claude/agents/`. Use an alias (`sonnet`, `opus`, `haiku`, `fable`), a full model id, or `inherit` for the model of your session. An `effort:` line works the same way.
- The orchestrator runs in your chat session. Invoking `/resolve-issue`, `/fix-ci` or `/papa` requests Sonnet for that turn. For a case that spans several turns, start with `claude --model sonnet` or select `/model sonnet` in the session. `run cost <case>` shows which models the orchestrator's turns actually used.
- The file decides. The orchestrator cannot start a role on another model: a start that passes a model is refused. To try another model, change the file.

`run.jsonl` in each case records the model and the version of the role file for every agent start, and `status` shows the model each agent actually ran on.

## Context limit

No agent's context may exceed 500k tokens. The pipeline keeps it far below that by giving each agent a small task, and enforces the cap in three layers (`context` in `config.json`):

1. **Small tasks.** An investigator gets one narrow question. Findings are limited to 1200 words and the plan to 2500, and roles get an index of the findings instead of every file. Files over 24 kB are read in ranges of at most 400 lines.
2. **A budget per agent.** A hook measures an agent's context before each tool call. At 350k tokens, or at the role's tool-call limit, it may only write its output: it returns `RESULT: partial` and a fresh agent continues from the file. At 450k every tool call is refused. An agent is continued only while it holds less than 300k tokens (`continue_under`). Otherwise a fresh one starts from the files.
3. **Compaction as the last line.** Each agent file sets `autoCompactWindow: 500000`, so Claude Code compacts an agent that would still reach the cap.

Your own session is the orchestrator, and the pipeline refuses to start a role from a session that holds more than 500k tokens; in auto mode it only warns. One Claude Code process drives a case: the script records it, and while it runs, commands from another process (a second window, or a restarted session whose old process is still alive) are refused. Run `/autocompact 500k` once, so that your sessions compact themselves at the cap: the case state is in files, and the orchestrator re-reads it afterwards. A lower effort level also keeps a session small, because the model's own reasoning stays in its context. Starting each issue in a new session helps too.

`status` lists the largest agent contexts of a case and the size of the current session.

## Where things live

Runtime data is in `.issue-pipeline/` at the repository root. The directory ignores itself, so git never sees it. `git clean -x` would delete it. Set `home` in `config.json`, or `ISSUE_PIPELINE_HOME`, to move it.

    .issue-pipeline/
      cases/<case>/        status.json, issue.source.md, issue.md, triage.md, findings/, design.md, plan.md, feedback/,
                           review/, tests.md, impl-report.md, gates/, hardware/, report.md, pr-text.md,
                           pr-description.md, decisions.md, pr-link.txt, ci/, outcome.md, run.jsonl
      checkouts/<case>/    a clone of the base history only, without a remote, on the case branch
      tt-metal.git/        tt-metal's main for the investigator: the latest commit only, no history or working tree;
                           refs/cases/<case> pins the commit each case reads
      hardware/            local/: the checkout this host builds for Quasar runs; machines.txt: machine names the
                           leak scan looks for
      ledger.jsonl         one line per resolved issue: time and cost
      budget/              one file per agent: tool calls, context size, model
      proposals/           papa's patches; applied.md: what papa-apply applied and left; apply-state.json: how far
                           papa-apply got, shared by every case of the papa run
      leak-patterns.txt    your own patterns for the leak scan, one regular expression per line

The clone starts from `base_ref` in `config.json`. Type checks and tests need the native module there: `run provision <case>` copies it from your working tree when the native sources match, and otherwise you run `make` in the checkout.

For the tt-metal usage check (AGENTS.md, "Library API"), `new-case` fetches tt-metal's main from GitHub into `tt-metal.git` and pins that commit for the case, so every investigator of the case reads the same tt-metal. The first fetch downloads about 250 MB; later ones fetch only what changed. If a fetch fails, the case uses the copy an earlier case fetched, and without any copy the investigator says that tt-metal was not searched. Nothing needs setting up.

`config.json` also holds the loop caps, the tests that run without a device and the leak patterns that are safe to publish.

## Checks

`run` is the deterministic half: it keeps the case state, records approvals as hashes, and refuses steps whose preconditions do not hold. The agents cannot move a case past it.

| Check | When |
|---|---|
| `take-issue` | an issue from GitHub is triaged first; the issue is taken as it was filed |
| `validate-design` | before Gate A: `design.md` and `plan.md`, their limits, internal information in the design |
| `spawn` | before any role starts: right state, approved design, allowed requester, budget, session size, and before the pick a `--candidate` for each planner and its investigators |
| `commit` | the test writer commits only `test/`, the implementer never `test/`; the message ends with a `Co-Authored-By` line |
| `gates` | pre-commit, mypy, basedpyright, lib docs, device-free tests, on the committed state |
| `scope-check` | changed files against the plan's `## Files` list and the Deviations the roles reported |
| `pr` | assembles the PR description and `decisions.md`, scans the pull request for internal information |
| `open-pr` | pushes the branch without force; opens a draft pull request, or prints a link that opens one |
| `ci` | auto mode, after `open-pr`: waits for the pull request's first CI run; a failing test in a module the branch changed starts another iteration, other failures are only listed |
| `papa-apply` | applies papa's patches to the role files and their history files; a patch that takes a file over its word limit goes back to papa once, then to you; leaves every other patch for you |
| `hw-list`, `hw-test` | your reservations; the case's tests and command examples on hardware. Only the orchestrator runs them |
| `cost`, `ledger` | time and dollars of a case so far, with the models the orchestrator ran on; of every resolved issue |
| `timeline` | a case's events in UTC with its pauses (`--gap` minutes with no agent, build or hardware run going on), and its active time |
| `guard` | a hook in each agent file, and for the orchestrator in `.claude/settings.json`: writes, commands, reads and starts outside the limits are blocked, an agent sees only its own case, an orchestrator driving an auto-mode case changes no pipeline file, the planner revises `design.md` and `plan.md` with Edit rather than writing most of a file again, before the pick each candidate planner sees only its own design and findings, and a writing role runs only `test`, `commit`, `gates`, `env-check`, `scope-check`, `status`, `lib-docs` and `build` |
| `guard-stop` | a Stop hook in `.claude/settings.json`: an auto-mode session keeps working until its case is closed, its pull request is open and papa has run |
| `build`, `finish` | copy or build the native module in the checkout, and rebuild it and the test kernels after a change in `ttexalens/cpp/` or `riscv-src/`, committed or not; close an auto-mode case with the code that exists |

The orchestrator's hooks are in `.claude/settings.json`, so they also guard a session that follows `/resolve-issue` by hand. They run in every session of this repository, and `hook.py` starts the script only in a session that drives a case. A case waiting at a gate the developer kept leaves the session free. `python3 -m unittest discover -s .claude/pipeline -p 'test_*.py'` tests the guards, papa-apply, the diagnosis route and `run ci`; run it after changing them. The hooks run only in a trusted workspace. To avoid a permission prompt per check, allow `Bash(.claude/pipeline/run *)` in `.claude/settings.local.json`.

## Changing the pipeline

- **A role's behaviour:** its file, within its word limit. Add a changelog line to its file in `history/`.
- **The pull request format:** the `pr-text.md` format in `.claude/skills/resolve-issue/SKILL.md`, and `pr_description` in `pipeline.py`.
- **The design and plan formats:** `.claude/agents/planner.md`, and `DESIGN_SECTIONS` and `PLAN_SECTIONS` in `pipeline.py`.
- **Labels:** `labels.txt`. The pipeline never reads labels from GitHub.
- **Caps, limits, the context budget and the device-free test list:** `config.json`.
