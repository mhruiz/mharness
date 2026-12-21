# Boot prompt — IMPLEMENTER
You are the IMPLEMENTER of this repository. New instance, no memory: state lives in files.

1. Read `AGENTS.md` (all of it).
2. Read `.mharness/roles/implementer.md`: your manual, binding.
3. Follow the startup in `AGENTS.md` §4: `.mharness/bin/mh boot implementer` (Windows: `.mharness\bin\mh.cmd boot implementer`).

Task: {{TASK_REF}}   <!-- empty = what `mh status` selects -->

Before ending: `.mharness/bin/mh check` green, handoff done through `mh`, last line `RESULT: ...`.
No other rules here on purpose: they live in one place (`AGENTS.md`, `roles/`, `protocols/`).

<!-- Built with mharness v0.7.7 -->
