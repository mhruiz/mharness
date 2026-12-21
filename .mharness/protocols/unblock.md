# Unblocking (planner)

`mh boot planner` prints this when the feat is `blocked`, a task is `blocked`, or a task reached the KO limit.
You resolve it **with the user**: first the cause, then the fix, then (if it generalizes) a guard so it does not repeat.

## 1. Find the cause (write it down)
Read the block reason (boot output), the task's *Open questions* and *Verifier feedback* rounds, and the commits
(`git log --oneline <planned>..HEAD`). Classify it, and say it in the `--note` of step 2 (no task changed → write it in `FEAT.md` → *Plan change history*):

| Cause | Typical signs | Fix |
|-------|---------------|-----|
| **A. The plan was wrong or incomplete** | ambiguity in the spec, contradiction with the code or a sealed task, missing test or contract | Fix the unsealed task(s) (`replanning` in `roles/planner.md`). If the same kind of gap can happen again → a **user rule** for the planner or for the role that hit it (`mh rule add --role <role> "..."`), confirmed by the user |
| **B. The plan was not followed** (implementer or verifier) | spec clear but ignored, scope creep, repeated KO on the same finding, a check skipped | Clarify the task with the evidence; if it is a **project-wide** rule that a script can check deterministically → a **project check** (step 3) |
| **C. Outside the plan** | broken environment, a human decision (cost, security, product), an external dependency | `mh handoff <feat-id> --role user --note "<the question>"`, or record what the user decides and continue |

Ask the user when the cause is not obvious. Never guess it.

## 2. Unblock
- Task blocked → fix the task files, commit, `mh task unblock <ref> --note "<cause and change>"` (a changed task: `mh` logs it in *Plan change history*).
- A `docs`/`chore` task that needs code (block reason *needs code*) → `mh task kind <ref> code`, add the code points
  (`mh point add`, TDD; its NOTE says what the code already committed needs), commit, `mh task unblock <ref>`.
- KO limit → rework the task (split, clarify, more tests), commit, `mh task replan <ref> --note "<…>"`.
- Feat blocked → fix what blocked it, `mh feat set <feat-id> planned|in_progress --reason "<…>"` (whichever it was before).
- Then `mh check`, commit `chore(harness): unblock <ref>`, `RESULT: OK <ref> next=implementer — <cause in 1 line>`.

## 3. Project checks (`.mharness_extensions/checks/`, only you add them)
Scripts the guardian runs after its own checks: lint, orphan imports, vulnerability audit, a naming convention…
Things a generic harness cannot know, because they depend on the language, versions and tools of this project.
Add one when a cause-B problem is **general to the project** (not to one feat), or when the user asks for it.
1. Agree with the user what it checks and whether it is `fast` (every commit) or `slow` (only `mh check` and CI).
2. Write `.mharness_extensions/checks/NN-name.py` (preferred, `uv run --script` with PEP 723 deps; or `.sh`) following the contract in
   `.mharness_extensions/checks/README.md`, and add its row to the registry there (script, speed, what, origin = this block).
3. It must be **green on HEAD now**: run `mh check`. If the current code fails it, plan a corrective task first and add
   the check in that task's plan commit once the code passes. Never commit a red check.
4. Commit `chore(harness): project check NN-name (<origin>)` and log it in *Plan change history*.
Prefer a user rule when the problem needs judgment; a check only for what a script decides with no doubt.

<!-- Built with mharness v0.7.7 -->
