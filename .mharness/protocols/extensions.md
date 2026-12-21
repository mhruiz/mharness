# Extensions (`.mharness_extensions/`)

Everything this project adds to mharness or changes in it. The engine (`.mharness/`) is never edited: an upgrade replaces
it, this folder stays. A file here applies by being here; a name the engine does not know is an error, never ignored.

| I want to… | Where | Format |
|---|---|---|
| change a limit, a model, the language, the code roots | `config.toml` | `mh config` lists every key; `mh config limits.max_ko_rounds 4` writes one |
| say where worktrees go, which untracked files (`.env`) they get, how they are set up | `config.toml` `[worktrees]` | `protocols/parallel-work.md` |
| name feats, goals and branches my way (ticket ids) | `config.toml` `[ids]` (+ a script here) | `protocols/commits-and-ids.md` |
| say how to build, test and run the project | `PROJECT.md` | free text |
| tell the roles how I like things done | `user-rules/` | `mh rule add [--role R] "…"` |
| enforce something a script can decide | `checks/` | its `README.md` |
| teach a role a procedure of the project | `skills/` | `protocols/skills.md` |

## Who may change it
A person, the planner with the user, or any role through `mh rule add` when the user says so: in a commit of its own
(`chore(harness): …`), never mixed with a task. A task touches this folder only when its `files_owned` names it.

## What cannot be extended
Removing or replacing a core role, protocol or command; the state machine; sealing, hashes, dependencies; the golden rules
(`AGENTS.md` §5). An extension asks for more or adapts the context, it never asks for less in silence.

## Contract
`.mharness_progress/FORMAT` keeps `extensions_api = 1`: it covers the TOML keys, the frontmatter of skills, and the environment
and exit codes of checks. Optional additions do not change it. A change of meaning does: then `mh upgrade` lists every
extension affected.

<!-- Built with mharness v0.7.7 -->
