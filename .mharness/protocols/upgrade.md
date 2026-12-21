# Upgrading

The engine (`.mharness/`) is the same in every project and read-only: an upgrade replaces it and then brings the rest up to
date with one command. Git is the backup: clean tree, own branch, nothing is committed for you.

## A project on any mharness (v0.2 or later)
From the project, with the **new** distribution somewhere else on disk:
```sh
git switch -c mharness-upgrade
/path/to/new/.mharness/bin/mh upgrade --into . --dry-run     # the plan; changes nothing
/path/to/new/.mharness/bin/mh upgrade --into .
git status                                                   # review, then
git add -A && git commit -m "chore: upgrade mharness"
```
Windows: `uv run --script C:\path\to\new\.mharness\bin\mh upgrade --into .`

From v0.6 on, replacing the folder by hand works too: delete `.mharness/`, copy the new one, run `mh upgrade`. Delete it
first: copying over it leaves old files behind, and the upgrade refuses and names them.
**Never do that from v0.5 or earlier**: the project's history lives inside `.mharness/` there. If it happened, any `mh`
command prints how to get it back from git.

### What it does
1. Refuses, before touching anything, when: the tree is dirty; the new engine is incomplete or older; a file of the
   project sits in `.mharness/` (it names it); the data comes from a newer format; a v0.5 project has a started task.
2. Puts the new engine in place, by its `MANIFEST`.
3. Migrates the data when its format is older (`.mharness_progress/FORMAT`). Patches of one minor version share the format.
4. `mh sync`: root `AGENTS.md`, installed agents, generated views, `.gitignore` / `.gitattributes` lines (only added).
5. Runs the guardian and prints what needs a person. Report: `.mharness_progress/local/upgrade-report.md`.
Running it again changes nothing. Sealed work is never edited. Hooks and CI keep working: they call `.mharness/bin/`.

Until `mh upgrade` runs, a new engine over old data only reads: every command that writes refuses and says so.

### An agent doing it
Follow the steps above; show the user the dry run first and the report after. Act on *for you to decide or do* only with
their OK: lines of application code or docs that name a moved path are theirs to change.

## v0.5 → v0.6: three folders
| Was | Is |
|---|---|
| `.mharness/state/`, `features/`, `roadmap/`, `decisions/`, `PROJECT_MAP.md` | `.mharness_progress/` |
| `.mharness/config.toml`, `PROJECT.md`, `user-rules/`, `checks/`, `skills/` | `.mharness_extensions/` |
| `.mharness/scratch/`, `LOCAL.md` (git-ignored) | `.mharness_progress/local/` |
| `.harness_old/` | `.mharness_progress/legacy/harness-old/` |

- **Finish started tasks first** (with v0.5): their commits carry the old paths. Open feats with tasks to do are fine.
- Files move whole (`git log --follow` works). Old paths are updated in rules, checks, skills, `PROJECT.md`, goals and
  unstarted tasks; sealed tasks keep citing the old ones (`.mharness_progress/README.md` has the table).
- `config.toml` keeps only what differs from `.mharness/defaults.toml`, plus the user's comments. Keys mharness never read
  are left commented out: an unknown key is an error now.
- In the archive, files some tools obey on their own (`AGENTS.md`, `SKILL.md`…) get the suffix `.archived`.
- A pull request with the move passes `--base`: sealed work is compared by content, wherever it lives.

New rules: nobody edits `.mharness/` (the guardian compares it with the `MANIFEST`), and a task touches
`.mharness_extensions/` only when its `files_owned` names it.

## v0.6.0 → v0.6.1
- **Set the test command** (with the user): `mh config project.test_command "<runs the whole suite>"`, or `"none"`. No plan with code is
  recorded without it.
- `ignore` / `exclude_dirs` entries want their reason: `"src/gen/** # generated"`. Until then, a warning (red with `--strict`).
- A `MODULE.md` that says nothing, or is missing, is written down as owed by the upgrade: it stops nobody.

## v0.6 → v0.7.0: one state file per feat
- Data format 4: `mh upgrade` gives each feat its `features/<feat-id>/feat.json` and each goal its `roadmap/goals/<goal-id>.json`;
  `state/state.json` keeps what is the whole project's. A goal's order is kept (as `after` where the numbers alone would
  not give it back). Two branches that move different feats no longer touch the same file.
- `mh sync` (the upgrade runs it) registers `mh merge-view` in `.git/config`: run `mh sync` once in every other clone.
- Branches still open from before the upgrade hold the old `state.json`: upgrade each (`mh upgrade` on it) before merging.
- New and optional: `[ids]` (names of the project), `mh branch suggest|start`, `[worktrees]` and `mh worktree new|list|rm`.

## From v1 (`.harness/` + `docs/progress/state.json`, before mharness)
Copy the new `.mharness/` and `BOOTSTRAP.md` into the project; `BOOTSTRAP.md` sends you here. `mh upgrade --dry-run`, then
`mh upgrade`. It refuses while a v1 feat is started and not closed (finish it with v1, or the user cancels it); planned feats
never begun are listed, not migrated. It does: settings of v1's `PROJECT.md` → `config.toml`; `MODULE.md` headings → English;
`docs/PROJECT_MAP.md` and ADRs → `.mharness_progress/`; the v1 hook unset; v1's own files → `legacy/mharness-v1/` (other files
in `docs/` and `scripts/` stay). What `.gitignore` hid stays hidden.

Then, with the user: rewrite `PROJECT.md` from `legacy/mharness-v1/.harness/PROJECT.md`; set the models; conventions that
differ → `mh rule add`; backlog and unstarted feats → goals and sketches; `mh install [--claude]`, `mh hooks install`,
`mh check`, `mh bootstrap finish`. Before committing, `git status --porcelain --untracked-files=all | grep '^??'` must list
nothing unexpected: an unexpected file is a `.gitignore` leak, add a rule.

## For whoever develops mharness
A new data format: bump `FORMAT` in `check_harness.py`, write `migrate_<n>(ctx)` in `upgrades.py`, register it in `MIGRATIONS`,
add a fixture test from the real previous release. Optional fields need no new format. After any change in `.mharness/`:
`mh manifest`.

<!-- Built with mharness v0.7.7 -->
