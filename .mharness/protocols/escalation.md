# Escalation

| Situation | What to do |
|-----------|------------|
| Ambiguous/incomplete/contradictory spec (implementer or verifier) | Write it under *Open questions*; `mh task block <ref> --reason "..."` (→ planner, who follows `protocols/unblock.md`). |
| A sealed task's test prevents the change | Same; the planner decides (corrective task in the open feat, or a new feat). |
| Sketch feat reached | `mh handoff <feat-id> --role planner --note "sketch reached"`. |
| `ko_count` ≥ `limits.max_ko_rounds` | `mh task ko` hands off to the planner automatically. The planner reworks the task (split, clarify) or asks the user, then `mh task replan <ref>` (ko_count → 0, escalations + 1). The guardian rejects a sealed task with ko_count ≥ limit and a running one over the limit without next_role planner/user. |
| Needs a human decision (cost, security, product) | `mh handoff <feat-id> --role user --note "<the question>"`. |
| Broken environment (DEV does not start, flaky tests unrelated to the task) | Stop, record evidence, `--role user`. Note machine quirks with `mh local add`. |
| Out-of-scope work discovered | *Out-of-scope observations* in the task; do not implement. The planner turns it into a sketch or task. |
| Bug in a sealed task | Never reopen. Feat open → the planner adds a corrective task; feat closing/done → a new feat with `--relates`. |

Never "solve it yourself" by skipping the role that owns it.

## Before you stop the feat
A block or an escalation costs a planner session with the user. Stop only when the answer changes **what the user or a
consumer observes**. If two readings of the spec behave the same, pick the simpler one, write it down (implementer:
*Out-of-scope observations*; verifier: **Accepted by the verifier** in the round) and go on. `mh boot planner`
lists those notes from the last closed feats; nothing is hidden, and nothing waits for it. Who decides what: `roles/verifier.md`.

<!-- Built with mharness v0.7.7 -->
