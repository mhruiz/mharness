# Skills (how a role does something this project repeats)

> A **skill** is a procedure of this project, written once: load the test data, regenerate the fixtures or the client,
> profile a slow test… Steps, commands, scripts. It is not a user rule (those are one-line preferences, `user-rules/`).

## Layout
One folder per skill: `.mharness_extensions/skills/<name>/SKILL.md` (+ scripts or references next to it). Frontmatter:
```
---
name: regen-fixtures
description: Rebuild tests/fixtures from the schema, whenever a task changes the schema
when: task
roles: implementer
status: sketch
---
```
`name` = folder name · `status: sketch` = proposed, not usable; no `status` = ready; only `mh` changes it · `source` (optional) =
the skill lives elsewhere and stays there · no inline comments (values are read as written).

## `when`: who gets it, and only then
| `when` | Reaches | Delivered |
|--------|---------|-----------|
| `task` (+ `roles: implementer, verifier`, default both) | only the tasks the planner assigns it to (`mh task new --skills`, `mh task skills`) | in full, in `mh boot implementer|verifier` of that task |
| `plan-record` | planner | in full, in its `mh boot`; `mh plan record` prints `SKILL NOW` |
| `task-start` · `task-submit` | implementer (every task) | idem, at `mh task start` / `mh task submit` |
| `task-ok` · `task-ko` · `feat-close` | verifier (every task / feat pass) | idem, at that command |
| `feat-done` | maintainer | idem, at `mh feat done` |
| `digest` | secretary | in full, in its `mh boot`, after mharness's own (`.mharness/skills/digest/`) |

A skill over `limits.module_md_outline_kb` arrives as an index of its sections. Several values: `when: task, feat-done`. Nobody else
sees a skill; the planner and the librarian see the catalog (one line each).

## Life of a new skill
1. **Proposed**, by the planner or at the user's request:
   `mh skill add <name> --when … [--roles …] --description "<what for, and when it is used>" --proof "<how we will know that it works>"`.
   Write under its *Proposal* whatever else the user said, and commit (`docs(plan): …`). It is a **sketch**: no role gets it and no task can use it.
   Dropped → delete its folder.
2. **Developed** by a normal task. A **new** planner session sees the sketch in its boot output and plans it with the user:
   - In a feat of its own, **before** the one that will use it: a sketch cannot be assigned, not even to a later task of the same feat.
   - `files_owned` names `.mharness_extensions/skills/<name>/`. Only text → `--kind docs`. With a script → `--kind code`,
     its tests in the project's suite, wherever the script lives.
   - The proof becomes checks in *Required unit tests*. One task writes `SKILL.md` whole; a big script may go in a task before it.

   The implementer replaces *Proposal* with the steps; the verifier tries the skill doing **only what it says**.
3. **Ready**: `mh task ok` writes it when it seals a task that touched the skill, and the planner can assign it. A task that is KO,
   blocked or cancelled leaves it a sketch, for the next planner.

**Changing a ready skill** is also a task that owns its folder, and the verifier tries it again. It stays in use meanwhile.

## Skills the project already uses
They are ready as they are, with no proposal: `mh skill add <name> --when … --source <path>` (pointer, stays in place) or
`--import <path>` (copied here).

## Rules
- Act outside the repository **only** as a skill you were given says.
- **No secrets here.** A skill names the environment variable or `LOCAL.md` entry it needs.
- The guardian checks the frontmatter, `when`, `source`, a `status` changed by hand, and the skills assigned to tasks.

<!-- Built with mharness v0.7.7 -->
