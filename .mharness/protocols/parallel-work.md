# Parallel work

The **orchestrator never runs tasks in parallel.** Parallelism is opt-in, manual, and only when it is safe.

## When allowed
Tasks in the same `parallel_group`, **without** dependencies between them, with **disjoint** `files_owned` (files and folders,
MODULE.md included). The guardian enforces it.

## Rules
- The planner declares `parallel_group` (`mh task new --group g`) and `files_owned` in each task. No guaranteed disjointness → sequential.
- Each parallel agent works in its **own worktree/branch** from the feat branch (`mh worktree new <branch> --base <feat branch>`)
  and merges back when sealed.
- The state of a feat is its own `feat.json`: different feats never conflict. Tasks of **one** feat on two branches share it:
  on conflict keep both tasks' changes and run `mh render`. `PROJECT_MAP.md`: keep both rows.
- The verifier verifies each task separately; the feat pass checks the integration of all parallel branches.
- A later sequential task waits until **all** tasks of the previous group are `done`.

## Several feats at once (a person's choice)
One branch per request (`protocols/commits-and-ids.md` § Branches), one worktree per branch, one session per worktree:
- `mh worktree new <branch> [--base B] [--path P] [--no-setup]`: the folder comes from `[worktrees] dir`
  (default `../{repo}.worktrees/{branch}`); it copies the untracked files `[worktrees] copy` names (`.env`…, never a
  tracked one) and `LOCAL.md`, then runs `[worktrees] setup` there (`pnpm install`…).
- `mh worktree list`: each worktree with its branch, uncommitted changes, whether it is merged, and its open feats.
- `mh worktree rm <branch|folder> [--delete-branch]`: says which files git does not keep go with it (the copied `.env`);
  refuses uncommitted changes, untracked files and commits not in the main branch unless `--force`.
- `mh worktree finish <branch|folder> [--into B] [--keep] [--delete-branch]`: the worktree is done: it merges its
  branch (`--no-ff`) into the main branch, or `--into B`, in the checkout that has that branch, then removes the folder.
  It changes nothing while an agent works in either folder, with uncommitted changes in either, with untracked files
  that were not copied there (`--force` loses them), with questions (`mh ask`) waiting there (answer them and resume the
  agent first: the agent's session belongs to that folder, so it cannot be resumed from the main checkout once the
  folder is gone; `--force` carries the questions along, but it also overrides a live session and loses untracked files), or when the merge
  conflicts: the merge is aborted and you merge by hand. `--keep` keeps the folder, and with it everything in it.
  Feats still open on the branch come along with their state; what only the worktree's git-ignored `local/` kept comes
  too: its `mh run` logs (for `mh stats` and resumes), its questions, its events (in `local/worktrees/`).

<!-- Built with mharness v0.7.7 -->
