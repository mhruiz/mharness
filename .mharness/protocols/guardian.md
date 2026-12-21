# The deterministic guardian (`mh check` → `.mharness/bin/check_harness.py`)

Three layers; none replaces the others:
| Layer | Guarantees | Applied by |
|-------|------------|------------|
| 1. LLM discipline | Quality, judgment, real TDD, exact scope | Roles + verifier |
| 2. Formal schema | Shape of the state, read whole (`schemas/state.schema.json`) | guardian when `jsonschema` is available (`uv run --with jsonschema`, CI) |
| 3. Executable invariants | Coherence between the state, MD files, modules and git | guardian |
| 4. Project checks | Project-specific deterministic rules (lint, imports, audits…) | guardian runs `.mharness_extensions/checks/` |

> The guardian checks **shape and coherence**, not **quality**. Green does not mean correct code: the verifier decides that.

## When
- **Every role, before its handoff** (`AGENTS.md` §5). Red = no handoff.
- **Verifier before sealing.** **Pre-commit** (`mh hooks install`). **CI** with `--base origin/<target> --strict`.

## What it checks
**Engine, files, configuration**
- `.mharness/` is the one its `MANIFEST` lists: a missing, edited or foreign file is an error (git-ignored ones are not).
- `.mharness_progress/FORMAT` fits the engine (else: `mh upgrade`). Mandatory files exist.
- `config.toml`: unknown keys and wrong types are errors. So is any unknown name in `.mharness_extensions/`.
- **Growth (warnings):** a `user-rules/` file over `limits.user_rules_max` rules or a rule over `user_rule_max_chars`;
  a `MODULE.md` over `limits.module_md_max_kb`. Installed `.claude/agents/mh-<role>.md` must equal what
  `mh sync` writes (error).
- `README.md` contains `Developed with the support of … mharness`.
- Root `AGENTS.md` is the one `mh sync` writes.
- `state/PROGRESS.md` and `roadmap/ROADMAP.md` equal what `mh render` produces (no hand edits).

**The state** (`state/state.json`, each `features/<feat-id>/feat.json`, each `roadmap/goals/<goal-id>.json`)
- Schema version = `FORMAT`, valid statuses, ids (`goal-…`, `feat-…`: built-in or `[ids]`, `Tnn`); a built-in feat id matches `branch`; a feat's goal exists.
- `sketch`: no tasks, no hashes, next_role planner/none, only `FEAT.md` with *Sketch notes*.
- **Hash paradox:** `planned_commit` null only before work starts. `done` task ⇒ `closed_commit` exists, ancestor of HEAD,
  `planned_commit` strict ancestor. `closing`/`done` feat ⇒ all tasks closed, `closed_commit` set; `closing` ⇒ next_role maintainer.
- **Loop breaker:** `ko_count` ≥ limit on a running task ⇒ next_role planner/user; on a sealed task ⇒ error.
- Dependencies exist, no cycles, started tasks have their dependencies `done`. Parallel groups: no inner deps, disjoint `files_owned`.

**Feat and task documents**
- `FEAT.md`, `PROGRESS.md`, `tasks/Tnn-*.md` exist with title and mandatory sections.
- Each task: `TDD mandatory`, ≥ 1 required test, flow tests `Confirmed by user: yes` (or `Not applicable`), resolved *Open questions*,
  still asks what was planned (warning; `mh task start|submit|ok` refuse: the planner records the reason of a change), an `OK` round if `done`, documented KO rounds ≥ `ko_count`.
- Feat `PROGRESS.md`: ≥ 1 point per task; `in_verification`/`done` ⇒ all ticked; `done` ⇒ each point with an existing commit hash.

**Modules**
- Each `PROJECT_MAP.md` path exists and has `MODULE.md`; each code folder (config `code_roots`, minus excludes/ignores and the folders that
  owe it, `module-docs.md`) has one; **orphan** MODULE.md (no code left) = error; mandatory sections, none empty nor template text.
  An `ignore` / `exclude_dirs` entry without its reason = warning.

**Skills** (`.mharness_extensions/skills/<name>/SKILL.md`): frontmatter with `name` (= folder), `description`, `when` (`task` and/or known
events; `roles` of a task skill ⊆ implementer, verifier); an optional `source` must exist; the `status` of a proposed
skill is still `sketch`; skills assigned to open tasks exist, are ready task skills and go to allowed roles.

**Immutability (`--base <ref>`):** feats/tasks `done` at the base are unchanged and their task files
identical, by content (also when the base still has the v0.5 layout); archived files in `legacy/` are not edited;
`module_debt` is not longer.

## Project checks (`.mharness_extensions/checks/`)
A fourth, project-specific layer: scripts the **planner** adds when a rule is deterministic and general to this project but
depends on its language and tools (lint, orphan imports, vulnerability audit…). Contract and registry: `.mharness_extensions/checks/README.md`.
- The guardian always validates the registry: every `NN-name.py|sh` has one row (`fast`|`slow`), every row has its script.
- It **runs** them only when its own checks are green, in name order; any failure = error, with the script's last lines.
- Which ones run is decided by who calls, deterministically (by flag, not by guessing the caller):

| Caller | Command | Project checks |
|--------|---------|----------------|
| pre-commit hook (any mode: core.hooksPath, pre-commit, husky…) | `check_harness.py` (no flags) | `fast` |
| every role before its handoff | `mh check` (= `--checks all`) | `fast` + `slow` |
| handing over and sealing a task | `mh task submit`, `mh task ok`: everything committed, guardian, then the tests (`project.test_command`) | `fast` + `slow` |
| CI | `check_harness.py --base origin/<target> --strict` | `fast` + `slow` (`--base` implies all) |
| skip them (debugging the guardian itself) | `--checks none` | none |

## Not checked (verifier's job)
Test quality, scope of the diff, truthfulness of `MODULE.md`, flows.

## Warnings vs errors
Error = blocks (exit 1). Warning = informs (blocks only with `--strict`). Exit 2 = environment/usage problem.

## Ignoring what you cannot fix
`config.toml` → `[modules] ignore` (globs, e.g. `vendor/**`) and `exclude_dirs`. Use it for vendored/generated code,
never to hide harness violations in your own work.

## Extending
Add rules to `check_harness.py` only if **deterministic** and cheap. Rules needing judgment belong to the verifier.

<!-- Built with mharness v0.7.7 -->
