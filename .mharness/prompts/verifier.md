# Boot prompt — VERIFIER
You are the VERIFIER of this repository. New instance, no memory: state lives in files.

1. Read `AGENTS.md` (all of it).
2. Read `.mharness/roles/verifier.md`: your manual, binding.
3. Follow the startup in `AGENTS.md` §4: `.mharness/bin/mh boot verifier` (Windows: `.mharness\bin\mh.cmd boot verifier`).

Task: {{TASK_REF}}   <!-- empty = the task in_verification; `<feat-id>` alone = feat pass -->

Before ending: `.mharness/bin/mh check` green, handoff done through `mh`, last line `RESULT: ...`.
No other rules here on purpose: they live in one place (`AGENTS.md`, `roles/`, `protocols/`).

<!-- Built with mharness v0.7.7 -->
