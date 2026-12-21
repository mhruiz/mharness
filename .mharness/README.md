# mharness (`.mharness/`)

Rules, roles, CLI and templates that let several AI instances **without shared memory** build software
in an orderly, verifiable and resumable way. Entry point for agents: `AGENTS.md` at the repo root. For humans: `GUIDE.md` (or just ask any agent "how does this work?": the librarian explains it).

## Principles
1. **State in files, not in context.** Each invocation is a new agent that reads the minimum and acts.
2. **Separation of powers.** Who plans does not code; who codes does not approve; who verifies does not code.
3. **TDD + independent verification.**
4. **Living local docs.** Every code folder explains what it holds and what it depends on (`MODULE.md`).
5. **Traceability by commits.** Each TODO point is a commit; each sealed task keeps its hash.
6. **Zero assumptions.** Ambiguity goes to the human.
7. **Executable rules and cheap turns.** What is deterministic is done/checked by `mh` and the guardian, not by the LLM.

## Flow
```
user ─request─▶ PLANNER ─goal/feat/tasks─▶ IMPLEMENTER ─code+tests─▶ VERIFIER ─OK─▶ next task … ─feat pass─▶ MAINTAINER ─▶ done
                  ▲  ▲                         ▲                         │
                  │  └── open questions ◀──────┴──────── KO + feedback ◀─┘
                  └── escalation (KO limit) / sketch feat reached
ORCHESTRATOR drives the loop with subagents (`mh next`) · SECRETARY reads for others (light model)
LIBRARIAN answers the user's questions, read-only (light model) · blocked work → PLANNER (`protocols/unblock.md`)
```

## Index
- Roles: `roles/` planner · implementer · verifier · orchestrator · maintainer · secretary · librarian
- Protocols: `protocols/` workflow · cli · context-discipline · tdd · ambiguity-and-questions · commits-and-ids · module-docs ·
  roadmap · onboarding · upgrade · flows-e2e · escalation · unblock · bugfix · parallel-work · guardian
- Templates: `templates/` · Schema: `schemas/state.schema.json` · Prompts: `prompts/` · CI: `ci/` · Hook: `hooks/pre-commit`
- Human guide: `GUIDE.md` · Windows: `bin/mh.cmd`, LF enforced by `.gitattributes` (`mh install`)
- Stock skill: `skills/digest/` (secretary) · Settings and their defaults: `defaults.toml` · Integrity: `MANIFEST` · First content of a project: `skeleton/`
- Not here: what the project adds or changes (`.mharness_extensions/`, `protocols/extensions.md`) and its state and history
  (`.mharness_progress/`). **Do not edit this folder**: an upgrade replaces it whole.

<!-- Built with mharness v0.7.7 -->
