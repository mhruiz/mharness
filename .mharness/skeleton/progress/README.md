# Progress

What was done in this project and what is left. Written by `mh` and the roles; nothing here is edited by hand except specs
(`features/`, `roadmap/goals/`), `PROJECT_MAP.md` and `decisions/`. `FORMAT` says which shape the data has. `local/` is this
machine only, git-ignored. `legacy/` is the read-only archive of what the project used before.

## Old paths
Until v0.5 everything was inside `.mharness/`. Sealed tasks are never rewritten, so they may still cite the old places:

| Old | Now |
|---|---|
| `.mharness/state/`, `features/`, `roadmap/`, `decisions/`, `PROJECT_MAP.md` | `.mharness_progress/`, same names |
| `.mharness/config.toml`, `PROJECT.md`, `user-rules/`, `checks/`, `skills/` | `.mharness_extensions/`, same names |
| `.mharness/scratch/`, `.mharness/LOCAL.md` | `.mharness_progress/local/scratch/`, `local/LOCAL.md` |
| `.mharness/scratch/runs/` | `.mharness_progress/local/runs/` |
| `.harness_old/` | `.mharness_progress/legacy/harness-old/` |

`.mharness/bin/`, `roles/` and `protocols/` did not move.
