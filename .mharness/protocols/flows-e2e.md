# Flow tests (E2E / system)

Some tasks/feats need to validate **complete flows** (several modules, real API, database...) on top of unit tests.

## When (the planner decides)
≥ 2 modules sharing a contract · endpoints/API · persistence · auth/permissions · external integrations · long or stateful
processes · anything where "unit tests pass" does not prove it works.

## What the task must say (`TASK.md` → *Flow tests*)
- **Flow** step by step (input → expected output).
- **Environment:** DEV instance, temp script, fixtures/test data (commands from `PROJECT.md`).
- **Validation criterion, agreed with the user:** ✅ positive example(s) and expected result · ❌ negative example(s) and how they must fail.
- `Confirmed by user: yes` (if `no`, the planner **must** ask before the plan is valid).

## Who runs it: the **verifier**
Smallest sufficient option: (1) start DEV and send requests (curl/HTTP client/CLI); (2) temp script in `.mharness_progress/local/scratch/`
(never committed); (3) an existing integration test.

## Record (in the round body passed to `mh task ok|ko --feedback`)
`Flow: <name> · Command: <...> · Input: <...> · Expected: <...> · Got: <...> · Result: OK/KO`

## Rules
Test data only, never real data, never production · leave the environment clean · flaky = KO until reproducible ·
a flow worth keeping → the verifier adds a point so the implementer turns it into an integration test.

<!-- Built with mharness v0.7.7 -->
