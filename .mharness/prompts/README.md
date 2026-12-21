# Boot prompts

Light, copyable **pointers** for tools that accept a system prompt, a command or a project rule.
They hold no rules: they name the role, point to `AGENTS.md` + `.mharness/roles/<role>.md`, and pass parameters (`{{...}}`).
The guardian enforces that each prompt points to its manual and stays ≤ 25 lines.

## Shortest form (enough for any tool that reads AGENTS.md)
```
act as implementer of feat-main-007-9f3a1c7e/T02
act as orchestrator of feat-main-007-9f3a1c7e, subagents sonnet medium
```
`mh next` prints the exact line for the next role; `mh launch <role>` prints how to start that chat in this project's tool.

## Wiring (check your tool's docs for syntax)
| Tool | Typical use |
|------|-------------|
| Claude Code | `mh install --agents` writes `.claude/agents/mh-<role>.md` (short tool list; Claude Code loads `AGENTS.md` into them by itself): `mh next` prints `AGENT: mh-<role>` for the orchestrator, and `claude --agent mh-<role>` starts a session as that role. Optional: `CLAUDE.md` = `@AGENTS.md` (`mh install --claude`). |
| Codex / OpenCode / Antigravity | They read `AGENTS.md`; send `act as <role> ...` as the message. |
| Cursor | A project rule per role (`.cursor/rules/`) referencing the prompt. |
| Aider | `aider --read AGENTS.md --read .mharness/roles/<role>.md` and paste the prompt. |

<!-- Built with mharness v0.7.7 -->
