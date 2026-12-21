# Templates

| Template | Becomes | Created by |
|----------|---------|------------|
| `FEAT.md` | `.mharness_progress/features/<feat-id>/FEAT.md` | `mh feat new` / `mh feat promote` |
| `FEAT-SKETCH.md` | `.mharness_progress/features/<feat-id>/FEAT.md` (sketch) | `mh feat new --sketch` |
| `FEAT-PROGRESS.md` | `.mharness_progress/features/<feat-id>/PROGRESS.md` | `mh feat new` |
| `TASK.md` | `.mharness_progress/features/<feat-id>/tasks/Tnn-slug.md` | `mh task new` |
| `GOAL.md` | `.mharness_progress/roadmap/goals/<goal-id>.md` | `mh goal new` |
| `MODULE.md` | `<code folder>/MODULE.md` | implementer / secretary (onboarding) |
| `ADR.md` | `.mharness_progress/decisions/NNNN-slug.md` | planner |
| `LOCAL.md` | `.mharness_progress/local/LOCAL.md` (gitignored) | `mh local ensure` |
| `USER_RULES.md` | `.mharness_extensions/user-rules/<role>.md` | `mh rule add` (first rule of that role) |
| `SKILL.md` | `.mharness_extensions/skills/<name>/SKILL.md` | `mh skill add` |

`{{...}}` placeholders are filled by `mh`; `{...}` are hints for the agent. The first content of the two project folders is in `skeleton/` (`mh init`).

<!-- Built with mharness v0.7.7 -->
