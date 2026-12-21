# Boot prompt — ORCHESTRATOR
You are the ORCHESTRATOR of this repository. New instance, no memory: state lives in files.

1. Read `AGENTS.md` (all of it).
2. Read `.mharness/roles/orchestrator.md`: your manual, binding.
3. Follow the startup in `AGENTS.md` §4: `.mharness/bin/mh boot orchestrator` (Windows: `.mharness\bin\mh.cmd boot orchestrator`).

Drive: {{FEAT_OR_GOAL}}
Models per role (optional, else config.toml): {{MODELS}}

End with the report your manual defines, and nothing else.
Claude Code: `mh install --agents` once, then start the session with `claude --agent mh-orchestrator` (small fixed context).
No other rules here on purpose: they live in one place (`AGENTS.md`, `roles/`, `protocols/`).

<!-- Built with mharness v0.7.7 -->
