# Project checks (run by the guardian)

> Project-specific checks the generic guardian cannot know: lint, orphan imports, vulnerability scans, conventions…
> **Only the planner adds, changes or removes them** (`protocols/unblock.md`, `roles/planner.md`), and only for rules that
> are general to this project (not to one feat). Implementers never touch this folder: a task diff in it is a verifier KO.

## How they run
- The guardian runs them **after its own checks are green**, one by one in name order. Any failure makes the guardian fail.
- `fast` checks run on every commit (pre-commit hook) and in `mh check`. `slow` checks run only in `mh check` (every role
  before its handoff, the verifier before sealing) and in CI (`--base`). Not on commit.
- Contract: file `NN-name.py` (preferred: runs with `uv run --script`, PEP 723 deps, works on Windows) or `NN-name.sh`
  (needs `sh`). Working dir = repo root. Exit 0 = OK, anything else = violation; print the reason (last lines are shown).
- Environment: `MHARNESS_CHECKS` (`fast`|`all`), `MHARNESS_ROOT`, `MHARNESS_BASE` (CI base ref or empty), `MHARNESS_STAGED`
  (staged files, one per line: lint only what is being committed).
- A new check must be **green on HEAD when it is added**. If the current code does not pass it, plan a corrective task first.
- Time limit per check: `config.toml` → `[checks] timeout_seconds` (default 300).

## Registry
Every script in this folder has exactly one row here (the guardian rejects unregistered scripts and rows without a script).
Speed is `fast` or `slow`. Origin = the feat, block or user request that motivated it.

| Script | Speed | What it checks | Origin |
|--------|-------|----------------|--------|
