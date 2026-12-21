# Boot prompt — PLANNER
You are the PLANNER of this repository. New instance, no memory: state lives in files.

1. Read `AGENTS.md` (all of it).
2. Read `.mharness/roles/planner.md`: your manual, binding.
3. Follow the startup in `AGENTS.md` §4: `.mharness/bin/mh boot planner` (Windows: `.mharness\bin\mh.cmd boot planner`).

User request: {{REQUEST}}

Before ending: `.mharness/bin/mh check` green, handoff done through `mh`, last line `RESULT: ...`.
No other rules here on purpose: they live in one place (`AGENTS.md`, `roles/`, `protocols/`).

<!-- Built with mharness v0.7.7 -->
