# mharness

A **multi-role harness for AI coding agents**. Built and measured on **Claude Code**; the onboarding has also been run
with Gemini in Antigravity. Any tool that reads `AGENTS.md` (Codex, OpenCode, Cursor, Aider…) should work through a
plain chat (*"act as planner…"*), untested; the token savings (`mh install --agents`, `mh run`) are Claude Code only.
Agents without shared memory take turns — **planner → implementer → verifier → maintainer**, driven by an optional **orchestrator**,
helped by a light-model **secretary**, with a read-only **librarian** to answer your questions — with TDD, independent verification, living module docs and a deterministic guardian.

Three folders, three owners: **`.mharness/`** is the engine (the same everywhere, read-only), **`.mharness_extensions/`** is how
your project works (settings, rules, checks, skills) and **`.mharness_progress/`** is what was done and what is left. It can be dropped into an empty repo or into an
existing project (with or without a previous agent harness), and adapts to it without touching the code.

## Install into a project
```sh
cp -r /path/to/mharness/.mharness /path/to/mharness/BOOTSTRAP.md /path/to/your-project/
cd /path/to/your-project && git switch -c mharness-onboarding   # recommended: reversible
```
Then open your agent there and say: **"read BOOTSTRAP.md"**. Requirements: `git`, [`uv`](https://docs.astral.sh/uv/).
Linux, macOS and Windows (PowerShell/CMD via `.mharness\bin\mh.cmd`; harness files are kept LF by `.gitattributes`).

The onboarding:
- checks git (clean tree, revertible) and `uv`;
- detects an **empty** repo (creates the scaffold) or an **existing** one (infers stack and commands, drafts every `MODULE.md`
  with light-model subagents, never changes code);
- detects a **previous harness** (AGENTS.md, CLAUDE.md, cursor rules, old state files…), imports its conventions and pending work
  (as roadmap sketches), and archives it in `.mharness_progress/legacy/`;
- records the user's preferences in `.mharness_extensions/user-rules/` (shared + per role), machine facts in `LOCAL.md` (gitignored);
- installs `AGENTS.md` at the root, the README line, and the guardian as a pre-commit hook (respecting pre-commit/husky/custom hooks).

## Upgrading
### Any mharness project (v0.2 or later)
In the project, with a clean tree and no started task:
```sh
git switch -c mharness-upgrade
/path/to/mharness/.mharness/bin/mh upgrade --into . --dry-run    # review the plan
/path/to/mharness/.mharness/bin/mh upgrade --into .              # new engine, data migrated, guardian run
git status                                                       # review, then commit
```
From v0.6 on you can also delete `.mharness/`, copy the new one and run `mh upgrade`. **Never replace the folder by hand in a
v0.5 or older project**: its history lives inside. The first jump to v0.6 moves it out (sealed work byte for byte, old paths
updated where it can be edited) and lists the lines of your own code that name a moved path. Your extensions and progress are
never overwritten; hooks and CI need no change. Details: `.mharness/protocols/upgrade.md`.

### From the v1 harness (`.harness/` + `docs/progress/`)
Copy the new `.mharness/` plus `BOOTSTRAP.md`, then ask the agent to "read BOOTSTRAP.md". It runs `mh upgrade`
(refuses while v1 feats are open), converts MODULE.md/PROJECT_MAP/ADRs and archives v1.

## Daily use
New to it? Ask any agent **"how does this work?"**, **"where are we?"** or **"how does module X work?"**: the
**librarian** (read-only, light model) answers from `.mharness/GUIDE.md`, the roadmap and the `MODULE.md` files.
```
<your request>                                        # no role + new request = planner
act as orchestrator of feat-main-007-9f3a1c7e         # autonomous loop with subagents, stops on blockers
act as implementer of feat-main-007-9f3a1c7e/T02      # or drive roles by hand
.mharness/bin/mh next                                 # prints the next prompt
.mharness/bin/mh launch orchestrator                  # how to start that chat in your tool
.mharness/bin/mh run --feat feat-main-007-9f3a1c7e    # Claude Code: the orchestrator loop as a command, no model
```
**Claude Code:** start the chat as the role instead of typing the phrase into a plain `claude` chat:
```sh
claude --agent mh-orchestrator --model haiku "act as orchestrator of feat-main-007-9f3a1c7e"   # interactive, starts at once
claude --agent mh-planner                                                                      # waits for your request
```
Same roles and flow; the chat starts with about a third of the fixed context (needs `mh install --agents` once).
Other tools (Codex, Antigravity, OpenCode, Cursor…) have no such switch: send the phrase as the first message.

## What is inside
| Piece | Purpose |
|-------|---------|
| `AGENTS.md` | Entry point: startup in ≤ 2 turns, golden rules, permission matrix |
| `roles/` | planner · implementer · verifier · orchestrator · maintainer · secretary · librarian |
| `protocols/` | workflow, `mh` cheatsheet, turn economy, TDD, ids/commits, module docs, roadmap, onboarding, guardian… |
| `GUIDE.md` | For humans: roles, how to ask, from a rough idea to a roadmap, manual sessions, orchestrator |
| `bin/mh` | CLI: `status --paths`, `next`, task/point transitions, goals/feats, rules, onboarding scan, install, hooks |
| `bin/check_harness.py` | Guardian: state, docs, modules, markers, generated views, git hashes; then the project checks |
| `defaults.toml`, `MANIFEST`, `skeleton/` | Every setting with its default · the hash of every engine file · first content of the other two folders |
| `.mharness_extensions/` | `config.toml` (only what you change), `PROJECT.md`, `user-rules/`, `checks/` (project checks the guardian runs), `skills/` (procedures the roles repeat) |
| `.mharness_progress/` | `state/`, `roadmap/`, `features/`, `decisions/`, `PROJECT_MAP.md`, `legacy/` (archive), `local/` (git-ignored) |

Key ideas of v0.2: ids `feat-{branch}-{NNN}-{hex8}`; **goals** and **sketch feats** for long-term roadmaps; deterministic
bookkeeping via `mh` (fewer tokens and turns); a maintainer role on a light model; every harness MD ends with
`<!-- Built with mharness vX.Y[.Z] -->` (`.mharness/VERSION`).

v0.2.1 (compatible with v0.2): blocked work goes to the **planner**, who finds the cause with you (`protocols/unblock.md`)
and may add a **project check** to `.mharness/checks/`; the **librarian** role; two **implementer tiers** (the planner marks
each task low/high, `mh next` gives the orchestrator the model, a low task goes high after a KO); **skills** for the project's
tools, imported from other harnesses instead of archived; markers of the same major.minor are compatible; upgrades through a
staged `.mharness.next/`.

v0.3 (same file formats as v0.2): measured on real sessions, the cost was the fixed context of each agent times its turns,
so **`mh install --agents`** writes Claude Code agents with a short tool list (about a third of the fixed context),
and `mh boot` prints the task and its points (one read less per launch); the **orchestrator is a dispatcher** (`mh next`
decides role, model, agent and every stop; its report is six lines, the planner finds causes); **user rules are capped**
and editable (`mh rule list|edit|rm`); **`files_owned` is checked** at `mh task submit`, with declared extensions
(`mh scope add --why`) that the verifier judges instead of blocking; a task file keeps only the **last verifier round**
(earlier ones in `Tnn-….rounds.md`); the guardian warns about oversized `MODULE.md`.

v0.4 (same file formats): **`mh run`** drives a feat in Claude Code with no orchestrator model (`mh next` →
`claude -p --agent`, logged, resumable) and **`mh launch`** prints how to start any role's chat in the project's tool;
tasks can be **inserted** before one that has not started (`mh task new --before`) and can be **`docs`/`chore`** (no
code: executable checks instead of unit tests); **size is measured and capped** (points per task at `mh plan record`,
real size at submit, `mh stats`, shown to the planner; a `MODULE.md` over its limit can only shrink); the implementer
sees the verifier's rules before submitting; context packets are gone.

v0.5 (same file formats): **feats close without an agent** (`mh feat done --commit` does the closeout; `mh run` and the
orchestrator run it, the maintainer only fixes what it refuses); **`MODULE.md` drops *Upstream*** and the reciprocity
warning (imports say what a module depends on; *Downstream* stays, existing files remain valid); `mh plan record`
refuses a plan that is not committed. v0.5.1: `mh run` and `mh stats` report **API calls** counted in the
session transcript (the turns `claude -p` reports were a fraction of the work). v0.5.2, fewer tokens per feat: the
implementer **tests its tests** before submitting (most round-1 KOs were a missing wiring test); `mh boot` gives an
**outline of big `MODULE.md`** files and agents read ranges, not whole files; `mh run` **resumes** the previous session
after a first KO when that is cheaper, stops at **`--max-cost`** and shows each step with **`--verbose`**; `mh task ko
--fix low` keeps a low task on the low model for a small fix; `mh task kind` works on blocked and started tasks. v0.5.3: `mh run` **computes when resuming pays** from the project's own runs (C ≤ F + 20·F/N); `mh task submit` refuses a ticked point without its commit. v0.5.4: the notes implementers and verifiers leave **reach the planner** (`mh boot planner`); the guardian warns when a `MODULE.md` is **near its limit**. v0.5.5: a resumed launch counts **only its own cost** (`claude -p --resume` reports the whole session's), in `mh run` and `mh stats`. v0.5.6: the upgrade **never deletes a file of the project**; `mh plan record` wants **`files_owned`** in code tasks; sealed tasks cannot be blocked; huge skills arrive as an index; lefthook.

v0.6 (**new layout**, migrated by `mh upgrade --into`): the engine, what the project adds and what it has done live in **three
folders**, so an upgrade replaces one and cannot lose the others; the engine is checked against its **`MANIFEST`**; settings
are **layered** (`mh config`) and a typo in one is an error; `FORMAT` stops an engine from writing data it does not
understand; what the project used before goes to a read-only **archive** (`mh legacy`).

v0.6.1 (same data format): **green means something**: `mh task submit` and `mh task ok` demand committed work, a green
guardian and the project's whole test suite (`project.test_command`) before the state changes, so roles no longer run it
by hand; **what was asked cannot change on the quiet** (the planner gives the reason once, the verifier sees it); **every
commit counts** for the scope, tagged or not; **a block does not hide** independent work. **Skills** have a life: proposed
as a sketch nobody can use, developed by a normal task, ready when the verifier has followed only what they say; the
secretary's `digest` is the first stock one. **Big projects** start green: `mh modules accept` writes down, once, the folders
that owe their `MODULE.md`; the list only shrinks, filler does not count, and what is left out says why. The onboarding
does not end with blanks. v0.6.2: the planner **shows its plan in the chat** and asks its open decisions there before creating anything.

v0.7.0 (data format 4): **parallel work without merge conflicts**: the state is **one file per feat** (`feat.json`) and per
goal, a goal's order comes from its feats, and `mh merge-view` (a git merge driver `mh sync` registers) renders the views
of the merged state, so two branches that move different feats merge and rebase clean. **One branch per request**: the
planner proposes it in the plan (`mh branch suggest`: new from the main branch, or reuse one) and creates it after the
user's OK (`mh branch start`). **`mh worktree new|list|rm`**: a folder per branch, with the untracked files it needs
(`.env`), `LOCAL.md` and a setup command. **Names of the project** (`[ids]`): feat, goal and branch names from a template
(`feat-{ref}-{num}` with `--ref PROJ-42`) or from a script of the project.

v0.7.1 (same data format): **questions through an app**: a session launched with `MH_ASK=app` (an app, or `mh run`)
asks with `mh ask` (one JSON: n questions, one or several choices each, a recommendation; the user can always write their
own answer or ask to go deeper) and ends with `RESULT: ASK <id>`; the app shows them, answers with `mh answer <id>` and
resumes the session with the message it prints. Both are logged in `local/events.jsonl`. `mh run` stops on a question
instead of losing it.

v0.7.2 (same data format): **what an app reads**: `--json` (or `MH_JSON=1`) on every command, refusals with a stable
code (`tests_red`, `out_of_scope`, `points_open`…); `mh next` names its case (`ready`, `task_blocked`, `ko_limit`…);
`mh run --json` gives a line per step and why it stopped, telling an agent's **quota, login and update** problems apart;
every change of state is a line of `local/events.jsonl`; `mh status --all`, `mh check`, `mh config` (with each setting's
comment) and the other listings answer in JSON; `mh ask` takes the plan to approve (`body`).

v0.7.3 (same data format): **what an app finds**: a registry of the projects on the machine (`projects.toml` in the
user's config folder), kept by `mh install`, `mh upgrade`, `mh register` and `mh unregister`; `mh doctor` lists the agent
CLIs in PATH (claude, agy, opencode, codex, grok) with their version and the flags to launch and resume each one, running
nothing but `--version`.

v0.7.4 (same data format): **who works where, and nothing ends in silence**: `mh boot` records each agent session (role,
what it works on, tool, model, worktree, pid) in the main checkout's `local/sessions/`; `mh status`, `mh next` and
`mh sessions` warn of a writer that died without changing anything or left uncommitted work, and of a live one with no
sign of work (`limits.session_stall_min`); a second writer in the same folder is told to stop, and `mh worktree rm`
refuses a folder with a live session. `mh run` stops with a reason when a launch ends without its `RESULT` line, has
tools denied, runs past `limits.run_launch_timeout_min` or finds another writer, and drives agy or opencode as well as
Claude Code (`[run] tool`, or `"agy:<model>"` per role).

v0.7.5 (same data format): **a worktree ends**: `mh worktree finish <branch>` merges the worktree's branch back into
the main branch (or `--into` another one checked out somewhere), then removes the folder; with an agent still working
there, uncommitted changes, untracked files that would be lost or a conflicting merge it stops, changing nothing, and
says why (`--json` codes for an app). When an agent's quota is spent, `mh run` says when it comes back (`resets_at`).

v0.7.6 (same data format): **`mh run` stops safely and goes on after a cut**: Ctrl+C or `mh run --stop` waits for the agent
at work; a second Ctrl+C, SIGTERM or `--stop --now` ends it; either way it says why (`interrupted`) and logs the launch. When an agent
was cut off (you, its quota, a crash, a power cut) and left uncommitted changes, `mh run` says who left which files (yours, changed later, apart) and you choose:
`--continue` (the next agent reviews and finishes them) or `--set-aside` (a git stash, and the step again).

v0.7.7 (same data format): **another provider goes on**: when a quota is spent, `mh run` goes on by itself with the next
of your list (`[run] fallback`, by priority; for every project with `--global`, or per project), or with the one you say
(`--tool agy`), with nothing to configure nor commit half way. A resumed session is live again for `mh sessions`, and
`mh worktree finish` never takes the folder of a `mh run` at work.

> Developed with the support of [mharness](.mharness/README.md).
