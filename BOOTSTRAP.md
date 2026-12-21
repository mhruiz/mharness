# BOOTSTRAP.md — installing mharness in this repository

> If this file exists at the root, **mharness is not installed yet**. It deletes itself at the end.
> Distribution = `.mharness/` (the engine: never edit it) + this file. `mh init` creates the two folders of the project:
> `.mharness_extensions/` (how it works) and `.mharness_progress/` (what is done and what is left).

## 0. If you are an AI agent
1. If `.mharness-source` exists at the root, this is the repo that **defines** mharness: do **not** run this. Stop and tell the user.
2. **Stop whatever you were doing.** Take no harness role: you are the **onboarder** until the end of this file.
   If the user asks for a feature first, explain that onboarding comes first and offer to start.
3. **Resume:** if `.mharness_progress/local/scratch/bootstrap-answers.md` exists, a previous session was interrupted. Read it, detect which
   phases are done, continue from the first incomplete one. Never redo what the user already confirmed.

## 1. Inviolable rules
- **Zero assumptions** (`.mharness/protocols/ambiguity-and-questions.md`): ask; never "I'll assume X".
- **Real ping-pong:** max **3 questions per batch**; closed options (2–4, your recommendation first, one-line trade-off) via the
  tool's question UI when it has one. Propose what you can infer and ask for confirmation; never decide silently.
- **Real versions and commands:** check them with the package manager/docs; run them to validate. Never invent.
- **Safety:** never read or write secrets (`.env*`, keys). No destructive actions, global installs or `git push` without
  explicit confirmation. **Never modify existing application code.**
- **Persistence:** after each confirmed block, append it to `.mharness_progress/local/scratch/bootstrap-answers.md` (gitignored).
- **Few turns:** batch commands and reads (`.mharness/protocols/context-discipline.md`).

## 2. Phase 0 — Preconditions (one call)
First find out the OS and shell you run in (POSIX sh/bash/zsh, or Windows PowerShell/CMD) and use its syntax
(`.mharness/AGENTS.md` §6). On Windows `mh` is `.mharness\bin\mh.cmd`.
```sh
git status --porcelain; uv --version; .mharness/bin/mh onboard scan
```
`mh onboard scan` reports git state, `uv`, manifests, code, legacy harness files, hooks and `platform` (OS, shell).
- **No git repo:** onboarding must be revertible. Offer `git init -b <main branch>` plus, if there are files, a snapshot commit
  `chore: snapshot before mharness` (user confirms). Do not continue without git.
- **Dirty working tree:** ask the user to commit or stash first.
- **No `uv`:** ask the user to install it: Linux/macOS `curl -LsSf https://astral.sh/uv/install.sh | sh`; Windows
  `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` or `winget install --id=astral-sh.uv -e`;
  or their package manager.
  Do not install it yourself without explicit permission. `mh` and the guardian run through `uv` (no global Python dependency).
- All fine: `mh init`, before writing anything else.
- Recommend doing the onboarding on a branch (`git switch -c mharness-onboarding`) so it can be reverted or reviewed.

## 3. Phase 1 — Detect the situation
From `mh onboard scan`, **propose** and let the user confirm:
- **Mode:** `empty` (no app code: create the project) or `existing` (code present: adapt to it, never alter it).
  For `existing`, ask: explore by yourself, or will the user describe it? (Both is fine.)
- **mharness v1 (`harness_v1.detected`):** this is an **upgrade**, follow `.mharness/protocols/upgrade.md` (it replaces the
  generic legacy step). If `harness_v1.open_feats` is not empty, **stop**: those feats must be finished or cancelled with the v1
  harness first (`mh upgrade` refuses anyway). `harness_v1.unstarted_feats` (planned, never begun) do not block: they are
  recreated later as v2 sketch feats. Show `mh upgrade --dry-run` to the user before running it.
- **Other previous harness:** `legacy_harness` lists AGENTS.md/CLAUDE.md/cursor rules/old state files… They will be analyzed and moved to
  the archive, `.mharness_progress/legacy/` (`.mharness/protocols/onboarding.md` §2).
- **Skills** (`skills_found`: `SKILL.md` files, e.g. how to regenerate the fixtures): kept working and registered for the roles that
  use them (`mh skill add --source|--import`), never archived blindly (`onboarding.md` §2).
- **Hooks / CI** already present (`hooks`, `ci`): they will be respected.

## 4. Phase 2 — Interview
`existing` mode: rounds A–E are **proposals from exploration** (`onboarding.md` §1) that the user confirms or fixes.
`empty` mode: ask them.

**One message, not a questionnaire.** The user may be new to all this. Send A–H together as **one** proposal with your
recommended answer filled in for every item, and ask only what you could not infer (usually: language, extra tools,
preferences). "Yes to all" must be a valid answer. Do not split the interview into several rounds; a small project
needs one exchange before you build.

- **A. Identity:** name, goal (1–3 sentences, for whom), project type, language for docs/feat content/commits
  (harness files stay English; code identifiers English), license, main branch.
- **B. Stack:** languages + versions, frameworks, database/ORM/migrations, local services (docker compose?), external APIs.
- **C. Dev tools:** package manager, linter/formatter/type-check, unit test framework, flow/E2E tool (or none), coverage (optional).
- **D. Commands:** draft the exact commands yourself and ask for confirmation: install, unit tests (all / one file), integration/flow,
  lint/format, type-check/build, start/stop DEV, DEV URL. Guardian is fixed: `.mharness/bin/mh check`.
- **E. Structure:** code roots, test folders and naming, folders to exclude from the MODULE.md rule (build, deps, generated, vendored) and why.
  Architecture conventions (layers, forbidden deps), error/logging style.
- **F. Preferences (→ `.mharness_extensions/user-rules/`):** how the user wants work done or tested that is not in A–E, for all roles or one role.
  Examples: "document every endpoint in `docs/openapi.yml`", "conventional commits in Spanish", "no new dependencies without
  asking", "verifier: always run the e2e suite", "implementer: no mocks for the database". Encourage them: preferences can be
  added any time later just by saying them. Short, concrete, one line each. Rules that would break `AGENTS.md` §5 → explain and do not add.
- **G. Agents and models:** which tools they use (Claude Code → also `CLAUDE.md`; Codex/OpenCode/Antigravity read `AGENTS.md`),
  whether subagents are available, and the model per role (`config.toml` → `[models]`): suggest a strong model for
  planner/verifier, medium for implementer, **light** for maintainer and secretary. KO limit (default 3).
- **H. Confirmation gate (blocking):** present a compact summary of everything and ask "Do you confirm, so I generate it?".
  **No project file is written before an explicit yes.** Save the confirmed summary in `bootstrap-answers.md`.

## 5. Phase 3 — Build
### `empty` mode: minimal scaffold
1. Minimal scaffold for the stack (`package.json`/`tsconfig`, `pyproject.toml`, `Cargo.toml`, `go.mod`…), only what was agreed.
   Official scaffolders must **never overwrite** `.mharness/`, `BOOTSTRAP.md`, `README.md`, `.gitignore`: generate in a temp folder
   and move what you need, or write files by hand.
2. Code and test folders, a trivial entry point and **one smoke test** proving the test command works (the only code written
   without a red test first). `.env.example` without real values if there is env config. `LICENSE` if chosen.
3. `docker-compose.yml` / CI only if agreed.
### `existing` mode
Follow `.mharness/protocols/onboarding.md` §1–3: legacy harness analysis + `mh legacy add`, MODULE.md via secretaries
(`module-scan`), `mh modules accept` for the folders left for later.

### Both
4. **`.mharness_extensions/config.toml`:** `language`, `main_branch`, `code_roots`, `test_command` (the whole suite; "none" = no tests), `exclude_dirs`, `ignore`, limits, models: only
   what differs from the defaults (`mh config` lists them, `mh config <section.key> <value>` writes one).
5. **`.mharness_extensions/PROJECT.md`:** rewrite with real values. No empty cells, no `{placeholders}`: `N/A — <reason>`.
6. **`user-rules/`:** one `mh rule add [--role <role>] "..."` per confirmed preference (chain them in one call).
7. **`LOCAL.md`:** `mh local ensure`, then `mh local add` for machine facts found (OS and shell, runtime paths, ports, version managers).
8. **`MODULE.md`** in every code folder (`mh modules missing` must print nothing; big `existing` repo: the important ones, then `mh modules accept`) and one `PROJECT_MAP.md` row per module
   (`` `path` `` | purpose | depends on).
9. **README.md:** `empty` mode → write a real, professional README (name, goal, status "just initialized", requirements, install,
   run, tests, quality, configuration, structure, license; only validated commands; no invented badges/URLs/features).
   `existing` mode → never rewrite it. In both, `mh install` adds `Developed with the support of [mharness](...)` if missing.
10. **Install:** `mh install` (+ `--claude --agents` if Claude Code is used: `--agents` writes the lean `mh-<role>` agents) → root `AGENTS.md`, `.gitignore` entries, generated views.
    `mh install` also adds `.gitattributes` rules so harness files stay LF on Windows checkouts.
    `mh hooks install` → guardian on pre-commit, respecting existing hook systems. Tell the user what local git config changed.
    Optional: copy `.mharness/ci/github-actions.example.yml` into their CI, adapted.
11. **Roadmap (optional):** if the user already described long-term plans, ask whether to record them now as goals and sketch
    feats (`mh goal new`, `mh feat new --sketch`), written in full. Legacy pending work was already turned into sketches.

## 6. Phase 4 — Validation (everything green)
In one or few calls: install deps · unit tests · lint/format · type-check/build · start DEV, check it answers, stop it (if any) ·
`.mharness/bin/mh check` → **OK**. Something fails and you cannot fix it without touching app code → stop and ask the user.
Never delete this file with red validation.

## 7. Phase 5 — Self-destruct and first commit
Final gate, all ✅: user confirmed (H) · scaffold or adaptation done · `config.toml`, `PROJECT.md`, `user-rules/` filled ·
MODULE.md + PROJECT_MAP complete · legacy files in `.mharness_progress/legacy/` · `mh install` + `mh hooks install` done · validation green ·
no secrets in the tree.

Then, in this order:
1. `mh bootstrap finish`: lists what is still blank (`PROJECT.md`, test command, code roots, reasons) and stops there; then deletes this file only if the guardian is green in installed mode (root `AGENTS.md`, README…),
   restores it otherwise, and prints the commit command.
2. Run that commit (`chore: install mharness vX.Y`). The hook runs the guardian: fix and retry, **never `--no-verify`**. No push unless asked.
3. Short report **in the user's language**: what was generated/moved, key commands, local config changes (hooks, `.gitattributes`).
   If you worked on an onboarding branch, say so and tell them the next step: review it and merge it into their working
   branch **before asking for the first feat** (feat ids carry the branch name; work planned on `mharness-onboarding`
   would be named after it). Offer to do the merge.
4. Then offer a short tour: explain `.mharness/GUIDE.md` simply (roles, the suggested path from a rough idea to a roadmap,
   manual sessions first, orchestrator later, sealed tasks, preferences) and how to start a chat in **their** tool: run
   `mh launch planner` and give them what it prints (Claude Code: `claude --agent mh-<role>`;
   other tools: the *act as …* phrase). Remind them they can ask *"how does this work?"* any time.

From here on, `AGENTS.md` rules.

<!-- Built with mharness v0.7.7 -->
