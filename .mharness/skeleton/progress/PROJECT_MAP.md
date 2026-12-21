# PROJECT_MAP — module index

> First place to look for "where does X live". One row per module; details in its `MODULE.md`.
> Updated when a module is born, changes, moves or disappears (planner specifies, implementer edits, verifier audits).
> The first column is the folder path in backticks (parsed by the guardian).

| Path | Purpose (1 line) | Depends on |
|------|------------------|------------|
| _(empty: filled by onboarding or as code is written)_ | | |

## Locating a bug
1. Find the module here. 2. Open its `MODULE.md`. 3. Check *Downstream* for the blast radius (who consumes it); its imports say what it depends on.
