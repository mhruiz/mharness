# Workflow: state machine and handoff

## Source of truth
| Data | File | Written by |
|------|------|------------|
| A feat, its tasks, statuses, hashes, `next_role` | `features/<feat-id>/feat.json` | `mh` only |
| A goal's title, number, status | `roadmap/goals/<goal-id>.json` | `mh` only |
| What is the whole project's (format, module debt, sketch skills) | `state/state.json` | `mh` only |
| Global human view (last 5, in progress, scheduled, backlog, blocked) | `state/PROGRESS.md` | generated (`mh render`) |
| Roadmap view | `roadmap/ROADMAP.md` | generated |
| Goal vision and long-term notes | `roadmap/goals/<goal-id>.md` | planner (+ maintainer change log) |
| TODO points (1 point = 1 commit) | `features/<feat-id>/PROGRESS.md` | `mh point …` |
| Task spec + verifier feedback | `features/<feat-id>/tasks/Tnn-*.md` | planner / `mh task ok|ko --feedback` |
| What each code folder holds | `MODULE.md` + `PROJECT_MAP.md` | implementer |

One file per feat so that **two branches that move different feats never touch the same file**: their merge has no
conflict in the state. The two views are merged by `mh merge-view` (a git merge driver `mh sync` registers in the
clone's `.git/config`): it works out the merged state from both sides and renders it. Without it, a conflict in a
view is solved by `mh render`.

The state files win for statuses/hashes; the feat `PROGRESS.md` wins for points. Discrepancy → whoever sees it fixes it with `mh`.

## Task states
```
            planner              implementer            implementer               verifier
 (none) ─mh task new─▶ todo ─mh task start─▶ in_progress ─mh task submit─▶ in_verification ─mh task ok─▶ done (SEALED)
                                                 ▲                                         │
                                                 └──────────── mh task ko (+feedback) ◀────┘
 Any time: mh task block → blocked (reason, next_role planner) · mh task unblock · planner: mh task cancel
```

## Feat states
```
 sketch ─mh feat promote─▶ planned ─first task start─▶ in_progress ─verifier: mh feat close─▶ closing ─mh feat done─▶ done
 blocked / cancelled: mh feat set <id> blocked|cancelled --reason "..."   (blocked → next_role planner: protocols/unblock.md)
```
- `sketch`: roadmap placeholder, no tasks. Nobody but the planner works on it; `mh next` stops there.
- `closing`: all tasks done, feat pass OK, `closed_commit` set. `mh feat done --commit` closes it with no agent (`mh run`
  and the orchestrator run it); the maintainer acts only when it refuses.

## Who does each transition
| Transition | Role | Command |
|------------|------|---------|
| create / promote / replan / cancel | planner | `mh feat new|promote|set`, `mh task new|replan|cancel`, `mh plan record` |
| `todo → in_progress → in_verification` | implementer | `mh task start`, `mh task submit` |
| `in_verification → done` / `→ in_progress` (KO) | **verifier only** | `mh task ok|ko` |
| feat `in_progress → closing` | verifier (feat pass) | `mh feat close` |
| feat `closing → done` | `mh run` / orchestrator / maintainer | `mh feat done --commit` |
| `→ blocked` | any role, with reason | `mh task block` |

## Handoff (mandatory at the end of every role)
Transitions set `next_role` and `handoff_note` automatically; add detail with `--note`, or `mh handoff <feat-id> --role R --note "..."`.
`next_role` ∈ `planner | implementer | verifier | maintainer | user | none`. Use `user` when only the human can unblock.
Then the last line of your answer: `RESULT: OK|KO|BLOCKED <ref> next=<role> — <note>`.

## Ping-pong rules
- Every invocation starts with `mh status` and ends with a `mh` transition + `mh check`.
- The same role may repeat (implementer after KO, next task).
- Max KO rounds per task: `config.toml` → `limits.max_ko_rounds`; then `mh task ko` escalates to the planner (`escalation.md`).
- State changes go in the same commit as the work that causes them (except hashes: `commits-and-ids.md`).

## Orchestration
Manual: you launch what `mh next` prints. Claude Code: `mh run` is that loop as a plain command (no model, no tokens
of its own; it launches each role with `claude -p --agent mh-<role>` and can be run again after any stop). Automatic in any tool: the **orchestrator** role (`roles/orchestrator.md`) loops `mh next` with subagents, one at a time.
The orchestrator is a dispatcher: `mh next` decides the role, the model and when to stop (blocked, KO limit, unresolved
*Open questions*, sketch). It reports the stop in a few lines; the planner, not the orchestrator, finds the cause.

<!-- Built with mharness v0.7.7 -->
