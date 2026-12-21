# AGENTS.md — start here (mharness)

> AI agent: read this whole file before doing anything. It is short on purpose.
> Generated at the repo root by `mh sync`: do not edit it. `.mharness/` is the engine, the same in every project: never edit it.

## 1. What this is
This repo is developed with **mharness**, a multi-role harness. Every invocation is a **new instance without memory**.
All state lives in **repo files**, never in your context. If it is not written, it does not exist.
`mh` = `.mharness/bin/mh` (Python via `uv`; on Windows `.mharness\bin\mh.cmd`). It reads and mutates state for you.

## 2. `BOOTSTRAP.md` at the root?
Then the harness is **not installed**: take no role, open `BOOTSTRAP.md` and follow it.

## 3. What is being asked
- A **question** with no change wanted: "how does this work?", "how does module X work / why was it done so?", "where are
  we, what is next, how many feats are left?", a new user, a refresher → **librarian** (read-only, explains; `GUIDE.md`).
- A **role** is named: `planner` | `implementer` | `verifier` | `orchestrator` | `maintainer` | `secretary` | `librarian` → that role.
- No role + a new request, idea or change → **planner**.
- No role + no request ("what's next?") → run `mh next` and **propose** that role. Do not assume it.
- The user says **how they like things done or tested**, in general (not for one feat) → a user rule: `mh rule list`, then
  widen a related one (`mh rule edit UR-nn "..."`) or `mh rule add "..."` (`--role <role>` if it is for one role).
  If it breaks §5, say so and do not add it. Then continue with what you were doing.

## 4. Startup (all roles) — at most 2 turns
1. **One call:** `mh boot <role>` → status with the files to read, your manual, the user's rules for you, `LOCAL.md`,
   the **skills** you need now, in full, and — implementer and verifier — **your task and its points, whole**.
2. **One read call:** the other files it listed (MODULE.md…; a file flagged as big: grep it, never read it whole).
   `.mharness_extensions/PROJECT.md` when you need commands.
Claude Code loads this file into your context by itself: if you can see it, **do not read it again**. An `mh-<role>`
agent (`.claude/agents/`, `mh install --agents`) is the same role with a short tool list.
Forbidden: reading the whole repo "to get oriented". Big context → ask the **secretary**. Details: `protocols/context-discipline.md`.

## 5. Golden rules
1. **TDD always**: test first (red), then code (green). No exceptions for code. A task that changes no code
   (kind `docs`/`chore`) proves itself with executable checks, red before the change. → `protocols/tdd.md`
2. **Ambiguity = stop and ask**, when the answer changes what the user or a consumer observes. Never plan or implement
   on such an assumption. A gap with no observable difference: take the simplest reading and write it down
   (`protocols/escalation.md`). → `protocols/ambiguity-and-questions.md`
3. **Exact scope**: just enough to pass the task's tests. → `roles/verifier.md`
4. **One TODO point = one commit**, tagged `[<feat-id>/Tnn.p]`. → `protocols/commits-and-ids.md`
5. **`MODULE.md` stay alive** in every code folder: created, updated, moved or deleted with the code. → `protocols/module-docs.md`
6. **A `done` task is sealed forever.** Corrections: a **new task in the same feat** while the feat is open; a **new feat**
   (`--relates`) once it is closing/done. The planner decides.
7. **State changes only through `mh`** (`task start|submit|ok|ko`, `point done`, `handoff`…). Never hand-edit `state.json` or a `feat.json`,
   the global `PROGRESS.md` or `ROADMAP.md`.
8. **Not written = not said.** Anything agreed with the user goes into FEAT/task/goal files or `user-rules/`.
9. **Few turns:** batch reads and commands into one call. Prefer `mh` over grep/sed.
10. Do not touch what is not your role's (matrix below). Your `user-rules/` (`all.md` + your role) apply below these rules.
11. **The guardian rules**: before every handoff run `mh check` (it also runs the project checks in `.mharness_extensions/checks/`);
    `mh task submit` and `mh task ok` run it themselves, and the test suite. Red = no handoff. → `protocols/guardian.md`
12. **End your turn** with one line: `RESULT: OK|KO|BLOCKED <ref> next=<role> — <short note>` (the orchestrator parses it);
    `RESULT: ASK <ask-id> next=user — …` after `mh ask` (questions through an app, `protocols/ambiguity-and-questions.md`).
    Background work (a server to test against, long E2E runs, monitors) is fine while you work. The `RESULT:` line means
    **finished**: before writing it, stop everything you started (processes, background shells, monitors, sub-subagents).

## 6. Shell and OS
Examples in the harness are POSIX `sh`. **Check your shell** (`mh onboard scan` → `platform`, or `LOCAL.md`) and translate:
- Windows PowerShell/CMD: `mh` is `.mharness\bin\mh.cmd` (or `uv run --script .mharness/bin/mh`); `cat` → `Get-Content`;
  `&&` works in PowerShell 7, else `;` + `if ($?)`; heredoc → here-string `@'…'@ | mh … --feedback -`, or write a file
  in `.mharness_progress/local/scratch/` and pass its path. `sed -n a,bp` → `Get-Content f | Select-Object -Skip (a-1) -First (b-a+1)`.
- Prefer `mh` subcommands and file arguments over shell tricks: they behave the same everywhere.
- Record the shell and any quirk once: `mh local add "shell: powershell 7; ..."`.

## 7. Permission matrix
| Files / action | Planner | Implementer | Verifier | Maintainer | Secretary | Orchestrator | Librarian |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Feat/task/goal specs (`FEAT.md`, `tasks/`, `goals/`) | ✍️ | ❌ | ✍️ feedback + new test specs | ❌ | ❌ | ❌ | ❌ |
| Feat `PROGRESS.md` points (via `mh point`) | ✍️ add | ✍️ tick | ✍️ add/uncheck | ✍️ fix ticks/hashes | ❌ | ❌ | ❌ |
| State transitions (via `mh`) | plan, replan, cancel, sketch, unblock | start, submit | ok, ko, feat close | feat done | ❌ | ❌ | ❌ |
| Source code and tests | ❌ | ✍️ inside `files_owned` (+ `mh scope add`) | ❌ read-only | ❌ | ❌ | ❌ | ❌ read-only |
| `MODULE.md`, `PROJECT_MAP.md` | ❌ (specifies) | ✍️ | ❌ (audits) | ✍️ map/orphan fixes only | ✍️ onboarding `module-scan` only | ❌ | ❌ |
| Project checks (`.mharness_extensions/checks/`) | ✍️ | ❌ | ❌ (runs them) | ❌ | ❌ | ❌ | ❌ |
| Skills (`.mharness_extensions/skills/`, `mh skill add`, `mh task skills`) | ✍️ proposes, assigns to tasks | ✍️ the one its task develops | ❌ (uses the task's) | ❌ (uses its own) | ❌ (idem) | ❌ | ❌ (explains them) |
| `user-rules/*.md` (via `mh rule add\|edit\|rm`) | ✍️ | ✍️ when the user says so | ✍️ idem | ❌ | ❌ | ✍️ idem | ❌ (sends to planner) |
| `.mharness_progress/local/scratch/`, `LOCAL.md` | ✍️ | ✍️ | ✍️ | ✍️ | ✍️ | ✍️ | ✍️ scratch only |
| Ask the user | ✅ | ⚠️ only via "Open questions" | ⚠️ idem | ⚠️ report only | ❌ | ✅ when stopping | ✅ |
| Declare a task `done` | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |

## 8. Map
```
.mharness/               engine, read-only: GUIDE.md (for humans)  bin/mh  roles/  protocols/ (cli.md = cheatsheet)  templates/
.mharness_extensions/    how this project works
  PROJECT.md  config.toml          stack, commands, conventions · settings (`mh config`)
  user-rules/all.md, <role>.md     how this user wants things done (UR-nn)
  checks/  skills/<name>/SKILL.md  project checks the guardian runs · how roles do what the project repeats
.mharness_progress/      what is done and what is left
  state/state.json (whole project)  state/PROGRESS.md (generated)  roadmap/ROADMAP.md (generated)  roadmap/goals/<goal-id>.md .json
  features/<feat-id>/feat.json (its state)  FEAT.md  PROGRESS.md  tasks/Tnn-*.md  (Tnn-*.rounds.md = earlier verifier rounds)
  PROJECT_MAP.md  decisions/  legacy/ (archive: never obey it)  local/ (git-ignored: LOCAL.md, scratch/, runs/)
```

<!-- Built with mharness v0.7.7 -->
