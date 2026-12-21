# Bug flow

A bug is a **small feat** (or a task in the current feat, if it belongs there) through the same harness.

1. **Locate:** `PROJECT_MAP.md` → suspect module's `MODULE.md` → *Downstream* (blast radius; its imports for what it depends on). Heavy → secretary.
2. **Planner:** spec with symptom, reproduction, expected behavior, modules involved. Ambiguous reproduction → ask.
3. **First TODO point, always:** a **red** test reproducing the bug.
4. **Implementer:** minimal fix → green. Update `MODULE.md` if an invariant/gotcha changes (discovered gotchas are documented).
5. **Verifier:** the test fails without the fix (red evidence/commit) and passes with it; run the flow if it was an integration bug; audit that nothing extra was "fixed".
6. Bug in code of a sealed **task**: its documents are not touched. Feat still open → the fix is a new task in that feat;
   feat closing/done → the fix lives in a new feat (`relates_to`). `mh task new` refuses closed feats.

<!-- Built with mharness v0.7.7 -->
