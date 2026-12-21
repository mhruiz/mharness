# Onboarding an existing repository

Used by `BOOTSTRAP.md` when `mh onboard scan` reports `mode_guess: existing` (or the user says the repo has code).
**Never change application code.** Everything here is documentation, configuration and moving old harness files.

## 1. Explore (with permission)
- Ask the user whether to explore by yourself or have them describe the project; both is fine.
- Light-model **secretaries** in parallel (if the tool supports subagents), one per top-level code folder from
  `code_by_top_dir`, mode `digest`: purpose, entry points, test layout, commands found in manifests/CI/Makefile.
  Without subagents, do it yourself, reading manifests and CI first (cheapest, most informative).
- Infer and **propose** (user confirms): stack, commands (from `package.json` scripts, `Makefile`, `pyproject`, CI jobs),
  code roots, test folders, folders to exclude (generated, vendored, migrations…).
- **Validate** every proposed command by running it (install, unit tests, lint, build). Failing commands: report; never "fix" code.

## 2. Previous harness (if `legacy_harness` is not empty)
It is the **mharness v1** harness (`harness_v1.detected` in the scan)? Use `upgrade.md` instead of this section.
Read the legacy files (secretary digest if large) and extract, citing files:
- **How it developed and verified**: workflow, review rules, testing policy, commit conventions → `PROJECT.md` → *Conventions*
  (*Inherited from a previous harness*) and, for preferences about how to work, `mh rule add "..."` (user confirms each).
- **Progress**: what was done, in progress, pending (TODO lists, state files, issue lists, plans).
  Pending work → one goal `mh goal new --title "Legacy backlog"` with a **sketch feat per pending item**
  (`mh feat new --sketch --goal <g> --title "..."`), sketch notes written in full with the source cited.
- Anything contradicting mharness golden rules: tell the user; mharness wins unless they decide otherwise (then a USER_RULE
  that refines, never overrides).
- **Skills** (`skills_found` in the scan: `SKILL.md` files of agent tools or a third-party harness, e.g. one that
  regenerates the fixtures): they are **capabilities, not conventions** — never turn them into user rules and never archive them blindly.
  For each one, show the user its path and description and ask: for specific tasks (`--when task`, the planner assigns it)
  or at an event (`--when feat-done`…, `protocols/skills.md`)? Then
  `mh skill add <name> --source <path> --when …` (stays where its tool loads it, e.g. `.claude/skills/`), or
  `--import <path>` (copied into `.mharness_extensions/skills/`; only then may the original be archived). `inside_legacy` set = the skill
  sits in a folder you would archive: register or import it **first**, and move only what the user agrees to.
Then `mh legacy add <name> <paths…> --why "<what it was>"` (to `.mharness_progress/legacy/<name>/`, read-only, instruction files put
to sleep) and complete its row in `legacy/INDEX.md`: what was kept and where, what is still worth reading. Never secrets.
Ask before moving tool configs that may also hold user settings (`.claude/`, `.cursor/`): move only agent instruction files.

## 3. MODULE.md for existing code
- `config.toml`: `code_roots`, `exclude_dirs`, `ignore` (code that will never have one: vendored, generated; each entry with its reason, `"src/gen/** # generated"`).
- `mh modules missing` lists the folders that need one.
- Fan out **secretaries in `module-scan` mode** (light model, parallel if possible), one subtree each; collect their
  `PROJECT_MAP.md` rows. Without subagents, write them yourself, leaves first.
- Spot-check 2–3 drafts against the code (the consumers listed in *Downstream* really import the module).
- More folders than can be documented **well** now: document the ones where work is coming, then `mh modules accept` writes the rest
  down as owed (`module-docs.md`). Never filler, never an empty `code_roots`.

## 3b. Names, branches, worktrees (one question)
Ask once, recommendation first: do they name work after tickets (`mh config ids.feat "feat-{ref}-{num}"`, `ids.branch`;
a script for anything else: `protocols/commits-and-ids.md`)? Branch per request: default `feat/{slug}`, `ids.branch none` = never.
Untracked files a fresh worktree needs to run (`.env`…) → `mh config worktrees.copy '[".env"]'`, and its setup command
(`worktrees.setup`, e.g. the dependency install of `PROJECT.md`). Nothing to say → leave the defaults.

## 4. Hooks and CI
`mh onboard scan` → `hooks`. `mh hooks install` respects an existing setup (pre-commit framework, husky, lefthook, custom
`core.hooksPath`, active `.git/hooks`); it only uses `core.hooksPath .mharness/hooks` when nothing exists. Existing CI: offer to add
the guardian job (`.mharness/ci/github-actions.example.yml`), do not rewrite pipelines.

## 5. README
Never rewrite an existing README: `mh install` appends the line `Developed with the support of [mharness](...)`.

<!-- Built with mharness v0.7.7 -->
