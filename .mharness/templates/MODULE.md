# {module name} — `{path/}`

> Last feat touching it: {feat-id/Tnn} · Last update: {date}
> Convention: in the *Downstream* table the first column is the module path in backticks (`` `src/common/logger` ``).
> What this module depends on is not written here: its imports say it.

## Purpose
{1–2 lines: what problem it solves and what it gives the system.}

## Business logic
- {rule / use case that lives here and nowhere else}

## Public contract
> Changing a `stable` row (signature, semantics, errors) requires the task to declare it in *Public contract changes*. Otherwise the verifier gives KO.

| Symbol / endpoint | Kind | Input | Output | Errors / side effects | Stability | Description |
|-------------------|------|-------|--------|-----------------------|-----------|-------------|
| `calculateTax` | function | `(amount: number, rate: number)` | `number` | throws `RangeError` if `rate < 0` | stable | Amount with taxes |

`Stability` ∈ `stable` · `internal` (do not use from outside) · `deprecated` (name the replacement).

## Downstream — who breaks if this changes
> Only consumers of `stable` rows of the contract above. The planner reads this table before changing one.

| Module | What it consumes | What breaks if it changes |
|--------|------------------|---------------------------|

## Invariants, key decisions and gotchas
- {...}

## Tests
- Location: {...} · Run: `{command}`

<!-- Built with mharness v0.7.7 -->
