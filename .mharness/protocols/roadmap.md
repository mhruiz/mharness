# Roadmap: goals and sketch feats

Long projects change on the way. The roadmap keeps the **focus** without pretending to know the details of the far future.

## Concepts
- **Goal** (`goal-NNN-slug`): a big outcome (weeks/months). File `roadmap/goals/<goal-id>.md`: vision, success criteria,
  long-term notes, change log. The **roadmap order** of its feats: by number, a feat created with `--after F` right behind F
  (each feat keeps its `goal` and `after`: two branches adding feats to one goal touch no common file).
- **Feat** belongs to at most one goal (`--goal`). Detailed feats have tasks.
- **Sketch feat** (`status: sketch`): a future feat known only roughly: title + *Sketch notes* (intent, expected outcome,
  open points, user context written in full). **No tasks.**
- `roadmap/ROADMAP.md`: generated view (`mh render`): goals, feats in order, status, tasks done.

## From a rough idea
The user may start with a big, vague idea. The planner turns it into **one goal + sketch feats** (the roadmap),
asking only what shapes the order and scope. Then it details the **2–3 most relevant or necessary feats** (recommending
which, the user confirms); the rest stay sketches until they are next.

## Rules
1. The planner may plan ahead with sketches instead of guessing details. Detail a sketch **only when it is next**
   (or the user asks): the world will have changed.
2. Nobody but the planner works on a sketch. `mh next` returns `STOP` on it; implementers and the orchestrator hand off
   to the planner (`mh handoff <feat-id> --role planner --note "sketch reached"`).
3. When a sketch is reached, the planner (with the user when needed) chooses: **detail** (`mh feat promote`), **adapt**
   (edit sketch notes / title), **split** or **insert intermediates** (`mh feat new --goal G --after F`), or **drop**
   (`mh feat set F cancelled --reason "..."`). Every change → goal *Change log* line.
4. Order of work = roadmap order: goals by id, feats in the goal's list, then feats without goal by number.
   The first open feat in that order is the active one; a sketch there blocks what follows.
   **A block does not.** When the active feat is blocked (the feat, its task, the KO limit), `mh next` and `mh run` offer the next
   one that is ready and does not wait for anything blocked, and keep the block in sight (`BLOCKED: …`). A feat waits for a blocked one
   when it comes after it in the same goal, when either *relates* to the other (`--relates`), or when it waits for a feat that waits.
   Feats under way go first; then the planned ones, up to the first sketch or unfinished plan that does not wait. `--feat F` never jumps.
   Two feats that look independent and are not → say it: `mh feat new --relates F`. Once unblocked, the feat goes first again.
5. Closing a goal is the user's decision (`mh goal status G done|dropped` by the planner).

## Feats vs tasks
Prefer **few feats with many tasks** (a feat = a coherent deliverable, typically 4–12 tasks). Many tiny feats multiply
plan commits, feat passes and closeouts.

<!-- Built with mharness v0.7.7 -->
