# TDD — mandatory in every task

## Cycle (per TODO point)
1. 🔴 **Red:** write the test. Run it. It must **fail for the expected reason** (not a syntax/import error). Keep 1 line of evidence for `mh point done --red`.
2. 🟢 **Green:** the minimum code that passes it.
3. 🔵 **Refactor:** clean up without changing behavior or scope; tests stay green.
4. Commit the point (test + code + docs that apply), tagged `[<feat-id>/Tnn.p]`.

## A good test here
- Describes **observable behavior**, not implementation. One case per test; the name reads like a spec.
- Covers the happy path, **negative cases**, edges (empty, null, limits, concurrency if relevant).
- Deterministic: no clock, network, order or global data dependence (use fakes/fixtures).
- Mocks only at **boundaries** (network, disk, clock). Never mock the unit under test.

## Levels
| Level | Written by | When |
|-------|------------|------|
| Unit | implementer | Always |
| Integration | implementer | If the task specifies it |
| **Flow / E2E** | **run by the verifier** | If the task/feat specifies it (`flows-e2e.md`) |

## Forbidden
Production code without a previous red test · `skip`/`xfail`/commented tests to "pass" · bending a test to match a bug ·
touching tests of **sealed** tasks (real conflict → escalate).

## Tasks without code (kind `docs` / `chore`)
Docs, config, CI, data: there is no unit to test, and inventing one is waste. The planner marks the task
(`mh task new --kind docs|chore`) and fills *Required unit tests* with **executable checks**: the exact command and its
expected result (`wc -c x.md` ≤ N, a grep that must print nothing, `mh check` without a warning, `git diff --stat` naming
only the expected files). The cycle is the same: run the check, see it fail (`mh point done --red "<check>: <output>"`),
make the change, see it pass. The verifier runs every check itself. `mh task submit` refuses such a task if its commits
change a file under `code_roots` other than `MODULE.md`, or a script of a skill: code needs a `code` task.

## Bugs
Every bug is fixed with a red test reproducing it **before** the fix (`bugfix.md`).

<!-- Built with mharness v0.7.7 -->
