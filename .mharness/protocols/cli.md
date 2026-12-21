# `mh` cheatsheet

`mh` = `.mharness/bin/mh` (runs with `uv`; Windows: `.mharness\bin\mh.cmd`, or `uv run --script .mharness/bin/mh` anywhere). Output is short on purpose. Refs: `<feat-id>/Tnn`, points `<feat-id>/Tnn.p`.
Every mutation re-renders `state/PROGRESS.md` and `roadmap/ROADMAP.md`.

| Need | Command |
|------|---------|
| Startup in one call | `mh boot <role> [--feat F] [--rules]` (status --paths + manual + your user rules + LOCAL.md; implementer/verifier: + the task file and its points; `--rules`: + `AGENTS.md` §5, for `mh-<role>` agents; planner on blocked work: + `protocols/unblock.md`; librarian: + `GUIDE.md`, `PROJECT_MAP.md`) |
| Where are we, what to read | `mh status [--feat F] [--paths] [--json]` (includes the feat's state file, `feat.json`) |
| How a person starts a session | `mh launch [role] [--feat F]` → `TOOL` + `RUN: claude --agent mh-<role> … "act as …"` (Claude Code with `install --agents`) or `SAY: act as …` (any other tool) |
| Drive a feat without an orchestrator model (Claude Code) | `mh run [--feat F] [--max N] [--max-cost USD] [--no-resume] [--continue\|--set-aside] [--tool T[:MODEL]] [--verbose] [--dry-run]`: `mh next` → `claude -p --agent mh-<role>` → … until `STOP`; one line per launch, log in `scratch/runs/<feat>.jsonl` (API calls, minutes, cost); after a task's first KO it resumes the role's previous session when it is on the same model, recent, and cheaper than a new one (C ≤ F + 20·F/N, F and N from this project's runs; never above `limits.resume_max_context_k`); `--verbose`: what starts and each action of the agent; exit 0 = feat done, 3 = stopped (run it again to resume) |
| Another provider in `mh run` | `mh run --tool agy[:MODEL]` (this run only, every role, also with `--continue`: nothing to configure nor commit) · by itself when a quota is spent: `mh config run.fallback '["agy:MODEL", "opencode"]' [--global]`, by priority; `--global` = the user's, for every project; the project's list goes before it, an empty one turns it off; one that ran out is left alone until its quota is back (15 min at least) · `mh config KEY VALUE --commit` / `mh config --commit`: config.toml alone in its own commit (the guardian judges only that file there, whatever an agent left half done) |
| Stop a `mh run`, and go on after a cut | `mh run --stop [--feat F]` (or Ctrl+C) → stops when the agent at work ends · `mh run --stop --now` (or a second Ctrl+C, SIGTERM) → ends the agent · an agent cut off by anything left uncommitted changes → `mh run --continue` (the next agent is told to review and finish them) or `mh run --set-aside` (they go to a git stash, the step starts again from the last commit) |
| Real size of past tasks | `mh stats [--feat F] [--last N]` → per task: tier, kind, points, commits, files, lines, KO rounds (+ API calls and cost when `mh run` drove it; calls are counted in the Claude Code session transcript, `—` when it is not found) |
| Close a feat (`closing` → `done`) | `mh feat done F [--commit]`: does the closeout itself (point hashes and ticks from tagged commits, modules, map rows, goal change log); anything that does not add up → refuses and lists it, one line each. `--commit` (clean tree): then `mh check` and commit `chore(harness): close F`. `mh run` runs it before ever launching the maintainer |
| What runs next | `mh next [--feat F]` → `PROMPT: act as …` + `ROLE` (+ `TIER`) + `MODEL` (+ `AGENT: mh-<role>` when installed) (+ `TRY FIRST: mh feat done F --commit` for a feat ready to close) · or `STOP: …` + `ROLE` (+ `TELL THE USER: …`) · `BLOCKED: …`: a blocked feat left behind while this work, which does not wait for it, is done (`protocols/roadmap.md` rule 4) · `NOT COMMITTED` when the last handoff is only on disk |
| Guardian | `mh check [--base origin/main] [--strict] [--checks fast\|all\|none]` (default all project checks; the hook runs only `fast`) |
| Questions through an app (`MH_ASK=app`) | `mh ask [--file F]` (JSON on stdin, `schemas/ask.schema.json`) → `ASKED <id>` + the `RESULT: ASK` line to end with · `mh ask list [--open]` · `mh ask show <id> [--message]` · `mh answer <id> [--file F]` (JSON on stdin) → the message to resume the session with · both in `local/events.jsonl`; `mh run` runs its agents in this mode and stops on `RESULT: ASK` |
| Branch of a request | `mh branch suggest --title T [--ref R]` → `reuse X` · `new X` · `stay X` (+ open work on other branches) · `mh branch start NAME [--base B]` (existing → reused; new → from `project.main_branch`; refuses uncommitted changes) |
| Worktree (several feats at once) | `mh worktree new BRANCH [--base B] [--path P] [--no-setup]` (folder from `[worktrees] dir`; copies `[worktrees] copy` and `LOCAL.md`; runs `[worktrees] setup`) · `mh worktree list` · `mh worktree rm BRANCH\|FOLDER [--delete-branch] [--force]` · `mh worktree finish BRANCH\|FOLDER [--into B] [--keep] [--delete-branch] [--force]` (`protocols/parallel-work.md`) |
| Goal | `mh goal new --title T [--slug s] [--ref R]` · `mh goal status G active\|done\|dropped` |
| Feat | `mh feat new --title T [--goal G] [--after F] [--sketch] [--relates F…] [--ref R]` (`--ref`: ticket for an `[ids]` template or script) · `mh feat promote F` · `mh feat set F blocked\|cancelled\|planned\|in_progress [--reason R]` |
| Plan hash | `mh plan record F [--commit H]` (after the `docs(plan)` commit: it refuses uncommitted plan files, a code task without `files_owned`, and code while `project.test_command` is not set; stamps new tasks too) · `--note "why"`: the planner changed what recorded tasks ask (everything in the task file but metadata other than `files_owned`, questions, observations, scope extensions and feedback); also taken by `task unblock\|replan --note` and `feat set --reason` |
| Task | `mh task new F --title T [--depends T01,T02] [--before T03] [--group g] [--tier low\|high]` (`--before`: runs before that not-started task, which then depends on it) · `mh task depends <ref> [--add Tnn] [--rm Tnn]` (not-started tasks) · `mh task submit` and `mh task ok` refuse uncommitted work, a red guardian and red tests (`mh config project.test_command`; last run: `.mharness_progress/local/tests.log`) · `mh task submit` refuses: unticked points, files outside `files_owned`, code in a docs/chore task, a `MODULE.md` over the limit that the task made bigger · `mh task tier <ref> low\|high` · `mh task kind <ref> code\|docs\|chore` (unsealed tasks, blocked or started included; `new --kind`; docs/chore: no code changes, checks instead of unit tests) |
| Task flow | `mh task start\|submit\|ok\|ko\|block\|unblock\|replan\|cancel <ref> [--note N]` · `ok/ko --feedback <file\|-\|text>` · `ok --commit H` · `block --reason R` |
| Points | `mh point add <ref> "text" [--round N]` · `mh point done <ref>.p [--red "..."]` · `mh point uncheck <ref>.p [--reason R]` · `mh point sync F` |
| Handoff | `mh handoff F --role R --note N` |
| User rule | `mh rule list [--role R]` · `mh rule add [--role planner\|implementer\|verifier\|…] "text"` (default: all roles; refuses over `limits.user_rules_max`) · `mh rule edit UR-nn "text"` · `mh rule rm UR-nn` |
| Scope | `mh scope add <ref> <path…> --why "reason"` (a file outside `files_owned` that the task needed, or that somebody else changed meanwhile; also while it is verified) · `mh scope check <ref>` (also run by `mh task submit` and `mh task ok`; every commit since the task started counts, tagged or not) |
| Skill | `mh skill add <name> --when task\|<event>[,…] [--roles implementer,verifier] --description "…" --proof "…"` (new: a sketch until a sealed task develops it) · `--source <path> \| --import <path>` (in use already: ready) · `mh skill list [--role R]` · per task: `mh task new … --skills a,b:verifier` · `mh task skills <ref> "<spec>"` |
| Local notes | `mh local ensure` · `mh local add "text"` |
| Modules | `mh modules missing\|orphans` · `relaxed` (left out and why, and who owes a `MODULE.md`) · `accept` (once: write down what is missing) · `move OLD NEW` (an owing folder was renamed): `protocols/module-docs.md` |
| Views | `mh render` |
| Settings | `mh config [--changed]` (values and origin) · `mh config limits.max_ko_rounds [4]` (read or write one) |
| Generated files | `mh sync` (root `AGENTS.md`, installed agents, views, ignore lines) · `mh init` (create what the project folders lack) |
| Upgrade | `/path/to/new/.mharness/bin/mh upgrade --into . [--dry-run]` · engine folder already replaced: `mh upgrade` (`protocols/upgrade.md`) |
| Archive | `mh legacy add <name> <path…> --why "…" [--dry-run]` · `mh legacy list` · `mh legacy restore <name> <path>` |
| Machine (for an app) | `mh register [--name N]` (this project in `projects.toml` of the user's config folder: `MHARNESS_CONFIG_DIR`, else `$XDG_CONFIG_HOME`/`~/.config`, `~/Library/Application Support`, `%APPDATA%`; `install` and `upgrade` do it too) · `mh register --list` · `mh unregister [PATH]` · `mh doctor` (agent CLIs in PATH and their version: only `--version` is run) |
| Onboarding | `mh onboard scan` · `mh install [--claude] [--agents]` (`--agents`: `.claude/agents/mh-<role>.md`) · `mh hooks install [--mode …]` · `mh bootstrap finish` |

## JSON (for an app)
`--json` on any command, or `MH_JSON=1` in the environment: one JSON document on stdout (`mh run`: one line per step, then
the summary). Codes are stable; new ones may be added.
- **Refusal** (exit 1): `{"ok": false, "error": <code>, "message", "details"}`. Codes: `not_found`, `uncommitted`,
  `guardian_red` (details: the errors), `tests_red` (command, exit, log, tail), `points_open`, `out_of_scope` (files),
  `kind_mismatch`, `tool_missing` (an agent CLI `mh run` needs is not in PATH), `bad_config`, `session_active`
  (`mh worktree rm|finish`: details, the live sessions), `open_asks` (`mh worktree finish`: details, the ids),
  `locked` (the registry of projects is being written by another `mh`: try again), `refused` (anything else).
  `uncommitted` details are the files (`mh run` too: it starts only on a clean tree; with `left_by: {feat, ref, role, tool,
  session, at, sure, files, others, edited, stop, ask}` when an agent of an earlier `mh run` left them: offer `--continue`
  and `--set-aside`). `files`: the agent's; `others`: changed since by somebody else (both flags refuse until they are
  committed or stashed); `edited`: the agent's, touched since; `sure: false`: `mh run` died with its agent, so any of them may be the user's;
  `ask`: it waits for that answer; `can_continue: false`: only `--set-aside` (that answer, `mh` cut while closing the feat, or
  no agent comes next). `settings: true` beside `left_by`, or without it: all that is not the agent's is config.toml: run
  `mh config --commit` and the same `mh run` again, without asking the user.
  `mh run`: `session_active` (another `mh run`, or an agent that outlived its own, details: the pid; with the two flags, any
  live writer) · `bad_state` (a state file cut half way: `--set-aside`) · `set_aside_failed` (details: the files git cannot
  stash) · `git_busy` (a merge or rebase half way) · `mh run --stop`: `not_running`.
- **`mh next`**: `{"kind": "prompt"|"stop", "code", "role", "feat", "ref", "prompt", "reason", "tier", "model", "agent",
  "try_first", "tell_user", "blocked_elsewhere": [{feat, reason}], "not_committed", "sessions_to_look_at": [session]}`. `code`: `ready` · `no_open_feats` ·
  `sketch_needs_planner` · `feat_blocked` · `feat_finished` · `needs_planner` · `needs_user` · `ko_limit` · `open_questions` ·
  `plan_changed_without_reason` · `verifier_without_task` · `no_task_can_start` · `task_blocked`.
- **`mh run`**: lines `{"step": {ref, feat, role, result, exit, calls, minutes, cost_usd, resumed, session}}` (also
  `{"blocked": …}`, `{"stopping": "after_agent"|"now"}`, `{"set_aside": {stash, name, files}}`,
  `{"switch": {feat, ref, role, from, to, model, resets_at}}`: a quota was spent and the next of `run.fallback` goes on), then `{"done", "feat", "stop", "launches", "ko_rounds", "resumed", "cost_usd", "log", "tasks", "tell_user"}`.
  `stop.reason`: `done` · `next_stop` (+ the `mh next` code) · `no_progress` · `launch_limit` · `cost_limit` · `ask` (+ ask,
  session) · `agent_failed` (+ `tool`, `kind`: `quota` (+ `resets` as the agent said it, `resets_at`: local ISO time when it could be read; null rather than a guess when the agent named a zone this
  machine cannot read; + `other_tools`: installed ones to offer with `--tool`; `spent`: {provider: when it comes back} of this run) · `login` · `update` · `other`) ·
  `no_result` (it ended without its `RESULT` line; + tail) · `tools_denied` (+ denied) · `timeout` (+ minutes) ·
  `writer_active` (+ sessions: another agent writes in this folder) · `interrupted` (+ `how`: `after_agent`, nothing was
  cut, or `now`, + role, ref, tool, session of the agent ended; `by`: the signal or `mh run --stop`) · `bad_state`
  (+ message) · `error` (+ message; only in the `run_stop` event: `mh run` itself failed). Any reason carries
  `uncommitted` (the files) when the last agent left some. A step cut off has `cost_usd: null`: it never said its cost.
  `mh run --stop [--now]` → `{"ok", "stopping", "runs": [{pid, feat, started}]}` once the run says it heard.
- **`mh sessions [--all]`**: `{"sessions": [session]}`; a session is `{id, role, ref, tool, model, worktree, branch, pid,
  status: active|ended, started, last_activity, ended, outcome: ok|no_change|left_changes|unknown, commits, stalled,
  dismissed, launched_by, warning, line}`. `--dismiss <id>|all`: seen, stop warning. `mh status --json` adds `sessions`
  (the live ones and the warnings). An app that launches an agent sets `MH_SESSION` (its id), `MH_TOOL`, `MH_MODEL` and,
  if it knows it, `MH_AGENT_PID`; else `mh boot` finds the agent CLI among its parent processes.
- **Screens**: `mh status --all` (every goal, feat and task, scope extensions, open questions, earlier rounds, open asks,
  notes for the planner) · `mh check` (`{"ok", "errors": [{path, message}], "warnings"}`) · `mh config [--changed]`
  (`[{key, value, default, origin, type, comment}]`) · `mh worktree list` · `mh branch suggest` · `mh stats` · `mh rule list` ·
  `mh skill list` · `mh modules relaxed` · `mh upgrade --dry-run` · `mh ask list [--open]` · `mh ask show`.
- **Worktree finish**: `mh worktree finish` → `{branch, into, path, merged, commit, removed, branch_deleted, open_feats,
  carried: {runs, asks, events}}` (what only the worktree's git-ignored `local/` held, carried into the checkout it merged
  into: `mh run` logs appended to its own, questions it lacks, events kept apart in `local/worktrees/<branch>.events.jsonl`);
  a `mh run` at work in either folder refuses too (`session_active`); refusals (nothing changed): `not_found`, `main_checkout`, `detached`, `bad_target` (--into is its own branch),
  `bad_args` (--keep with --delete-branch), `inside_target` (run from the folder it would remove), `target_not_checked_out`,
  `broken_worktree` (its .git file is gone: git cannot tell what would be lost; `git worktree repair`),
  `session_active` (details: the sessions: any live one in the folder that goes, a writing role in the checkout it
  merges into; the one running the command does not count), `open_asks` (questions waiting in the worktree: answer
  them there, or `--force` carries them along; `--force` also overrides `session_active` and `untracked`), `uncommitted` / `untracked`
  (details: the files), `merge_conflict` (details: the files; the merge was aborted). `remove_failed`: the merge is done
  (details: merged, commit, path, carried: the worktree's local data is already carried) but the folder stayed: `mh worktree finish` again once nothing holds it, or, where git no longer knows the folder, delete it and `git worktree prune`.
- **Machine**: `mh register --list` (`{registry, projects: [{path, name, engine, registered, exists}]}`) · `mh doctor`
  (`{engine, python, platform, registry, agents: [{name, path, version, session_id, resume, headless}]}`: the flags an app
  launches and resumes each CLI with; nothing reads a login).
- **Events** (`.mharness_progress/local/events.jsonl`, git-ignored, one JSON per line with `at`, `event`, `cmd`): `goal_new`,
  `goal_status`, `feat_new`, `feat_status`, `plan_recorded`, `handoff`, `task_new`, `task_status` (was, now, reason),
  `task_ko` (round, fix), `ask`, `answer`, `result` (the `RESULT` line of an agent `mh run` launched), `run_stop`, `run_set_aside` (stash, files), `run_switch` (was, now, model, resets_at),
  `session_start` (session, role, ref, tool, model, pid, worktree, branch), `session_end` (outcome, commits, minutes),
  `session_lost` (a writer gone without changing anything, or leaving uncommitted work), `session_stalled` (minutes),
  `worktree_finish` (branch, into, merged, commit, removed).
  Every event made inside a known session carries its `session`.

## One-call patterns
```sh
# implementer, per point
mh point done F/T02.3 --red "test_rejects_empty: AssertionError" && git add -A && git commit -m "feat(api): reject empty names [F/T02.3]"

# verifier, KO (feedback through stdin)
mh task ko F/T02 --fix low --feedback - <<'FB'
- blocking · src/api/users.py:41 · empty name accepted · expected 422
FB
mh point add F/T02 "test: empty name returns 422" --round 2 && mh check && git add -A && git commit -m "chore(harness): KO F/T02 round 2"
```

## Windows (PowerShell)
```powershell
$mh = ".mharness\bin\mh.cmd"
& $mh point done F/T02.3 --red "test_rejects_empty: AssertionError"; if ($?) { git add -A; git commit -m "feat(api): reject empty names [F/T02.3]" }
@'
- blocking · src/api/users.py:41 · empty name accepted · expected 422
'@ | & $mh task ko F/T02 --fix low --feedback -
```
Or write the round body to `.mharness_progress/local/scratch/fb.md` and pass `--feedback .mharness_progress/local/scratch/fb.md` (works in every shell).

<!-- Built with mharness v0.7.7 -->
