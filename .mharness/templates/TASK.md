# {{feat_id}}/{{task_id}} — {{title}}

## Metadata
- **Feat:** {{feat_id}}
- **Depends on:** {{depends}}
- **Parallel group:** {{group}}
- **Implementer tier:** {{tier}} — {why: low = mechanical / follows a pattern already in the code; high = new design, reasoning, first task of a new feat or module. Told to the user. Change it with `mh task tier`}
- **Kind:** {{kind}} — {code = TDD with unit tests · docs / chore = changes no code (docs, config, CI, data): the *Required unit tests* table holds executable checks instead. Change it with `mh task kind`}
- **Skills:** {{skills}}
- **files_owned:** {every path this task may touch, in backticks: code, tests, generated files, consumers of changed symbols. Globs and folders allowed. `mh task submit` checks the commits against it; `mh plan record` refuses a code task without it}

## Methodology (fixed, do not edit)
**TDD mandatory:** for every TODO point, first the unit test (red, with evidence), then the code (green), then refactor. One point = one commit. See `.mharness/protocols/tdd.md`. A task of kind `docs`/`chore` has no code to test: its red and green are the checks of *Required unit tests*, run before and after the change.

## Objective
{What must exist / behave when done.}

## Out of scope
- {...}

## Project context
| Module/folder | What it contains (business logic) | Depends on | Relevance here |
|---------------|-----------------------------------|------------|----------------|
| `src/...`     |                                   |            |                |

## Planning context
{Everything decided or explained with the user that this task relies on, written in full. The implementer and verifier never saw that conversation: no "as discussed", no references to chat. If nothing: "None".}

## Functional spec
{Behavior, rules, edge cases, errors.}

## Contract
{Signatures, endpoints, schemas, events. Or "Not applicable".}

**Public contract changes** (`stable` rows of some MODULE.md that change): {none | module · symbol · change · affected consumers (Downstream)}

## Required unit tests
<!-- Kind docs/chore: one row per executable check instead: When = the exact command, Then = its expected result (a number, an exit code, "no output"). -->
| # | Given | When | Then | Kind (+/−/edge) |
|---|-------|------|------|-----------------|
| 1 |       |      |      | +               |

## Flow tests
{"Not applicable: <reason>" or:}
- **Flow:** {steps}
- **Environment:** {DEV / temp script / fixtures}
- **Positive criterion:** {...}
- **Negative criterion:** {...}
- **Confirmed by user:** yes | no

## Docs impact
- [ ] Create `src/x/MODULE.md`
- [ ] Update `src/y/MODULE.md` (sections: {…})
- [ ] Delete/move `src/z/MODULE.md` (code removed or migrated)
- [ ] `.mharness_progress/PROJECT_MAP.md`: {new row / change / removal | no change}

## Definition of done
- [ ] All required tests exist and pass; full suite green
- [ ] Lint/type-check clean
- [ ] No out-of-scope changes
- [ ] Docs updated per "Docs impact"
- [ ] {specific criteria}

## Open questions
<!-- Must be EMPTY (or all resolved) for the task to be workable. Keep resolved ones with prefix ✅: `- ✅ Format of X? → JSON (user, date)`. The guardian treats any other line as pending. -->

## Out-of-scope observations
{Written by implementer/verifier; the planner decides.}

## Scope extensions
<!-- Files outside files_owned the implementer had to touch, one per line, written by `mh scope add <ref> <path> --why "..."`. The verifier judges each reason. -->

## Verifier feedback
<!-- Only the LAST round lives here ("### Round N — OK|KO · date", written by `mh task ok|ko --feedback`); earlier rounds move to `Tnn-….rounds.md` next to this file. -->

<!-- Built with mharness v0.7.7 -->
