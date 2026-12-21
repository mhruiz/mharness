# Commits, ids and branches

## Ids
- **Goal:** `goal-{NNN}-{slug}` → `goal-002-billing`. Created by `mh goal new`.
- **Feat:** `feat-{branch}-{NNN}-{hex8}` → `feat-main-007-9f3a1c7e`
  - `{branch}`: git branch with `/` → `-` (`feature/auth` → `feature-auth`).
  - `{NNN}`: sequential number for humans (3+ digits), next free one (kept in the feat's `feat.json` as `num`: it orders the roadmap; two branches may pick the same one).
  - `{hex8}`: random part of a uuid v7: unique even if two branches pick the same number.
  - Created by `mh feat new`. Folder: `.mharness_progress/features/<feat-id>/`.
- **Task:** `T01`, `T02`… inside the feat. Full ref `feat-main-007-9f3a1c7e/T02`; point `…/T02.3`.

### Ids of the project (`[ids]` in `config.toml`)
A project that names its work after its tickets changes the two ids above, never the task ids:
- **Template:** `mh config ids.feat "feat-{ref}-{num}"` → `mh feat new --title T --ref PROJ-42` makes `feat-PROJ-42-007`.
  Placeholders: `{num}` `{ref}` `{slug}` `{branch}` `{hex}`. A template with `{ref}` needs `--ref`.
- **Script:** `mh config ids.script ids/make_id.py`: a file inside `.mharness_extensions/`, asked first for every
  feat, goal and branch. It reads one JSON object on stdin:
  `{"kind": "feat"|"goal"|"branch", "title", "slug", "ref", "branch", "main_branch", "next_num", "existing": [...]}`
  and prints `{"name": "..."}`, or `{"name": null}` to leave it to the template. What it does inside is its own
  business (ask a service, count, hash); 60 s at most; exit code ≠ 0 stops the command with its stderr.
- Whatever makes it, an id starts with `feat-` / `goal-`, has only letters, digits, `_`, `-`, `.`, is at most 80
  characters and is new: `mh` refuses anything else. `mh check` reports a template with an unknown placeholder and a
  script that is missing.

## Branches
One request = one branch. The planner settles it **in the plan it shows the user**, before creating anything:
- `mh branch suggest --title T [--ref R]` → `reuse <current>` (not on the main branch: the work goes on there),
  `new <name>` (on the main branch: from `[ids] branch`, default `feat/{slug}`, or the script), or `stay <current>`
  (`[ids] branch = "none"`). It also lists open feats on other local branches: a request that continues them may go there.
- After the user's OK: `mh branch start <name>`: an existing branch is reused, a new one is created from
  `project.main_branch` (`--base` for another start). It refuses uncommitted changes. Then `mh feat new`.
- The user may always name the branch; a later request can be put on the same branch.

## One TODO point = one commit
Each point closes with **one commit** containing test + code + MODULE.md if applicable + the tick (`mh point done`).

```
<type>(<scope>): <imperative summary>  [<feat-id>/T02.3]

<optional body: why>
```
`type` ∈ `feat | fix | test | refactor | docs | chore`. The tag is mandatory except on harness commits;
`mh point sync` (run by `mh task submit|ok`) reads it to write the point's hash into PROGRESS.md.
A commit made while a task is under way that names no task under way counts as that task's: `mh task submit|ok` hold its files to
`files_owned`. Left out: what comes from the main branch, the progress folder, user rules, and what `chore(harness)` and `docs(plan)`
commits change in `.mharness_extensions/` or the generated files.

## Harness commits
- Plan: `docs(plan): <feat-id> <title>` (planner) → `mh plan record <feat-id>` → `chore(harness): record plan hash <feat-id>`
- Submit: `chore(harness): submit <ref>` · KO: `chore(harness): KO <ref> round N` · Seal: `chore(harness): seal <ref>`
- Feat pass: `chore(harness): feat pass <feat-id>` · Close: `chore(harness): close <feat-id>`

## Hashes in the state (`feat.json`)
A commit cannot contain its own hash, so:
- `planned_commit` = the `docs(plan)` commit, written afterwards by `mh plan record`.
- `closed_commit` = last verified code commit (HEAD the verifier reviewed), written by `mh task ok` / `mh feat close` before the seal commit.
Hashes are ≥ 10 hex. The guardian enforces: `planned_commit` null only before work starts; `closed_commit` exists and is an
ancestor of HEAD; `planned_commit` is a **strict** ancestor of `closed_commit`.

## Rules
- Atomic, green commits (module tests pass on each).
- Never `--amend` / `rebase` / force-push commits already referenced in the state. Never `--no-verify`.
- Do not mix points in one commit. The exception is points that cannot be separated (one test file change closes two):
  tag them all, `[<feat-id>/T02.5,T02.6]` or a range `[<feat-id>/T02.5-7]`; `mh point sync` gives each its hash. Never write a hash into PROGRESS.md by hand.

<!-- Built with mharness v0.7.7 -->
