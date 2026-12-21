# PROJECT.md — project configuration

> Filled during onboarding (`BOOTSTRAP.md`). Agents read it when they need commands or conventions.
> Machine-read settings (code roots, ignores, limits, models) live in `config.toml`, not here.
> No empty cells, no `{placeholders}`: what does not apply is `N/A — <reason>`.

## Identity
- Name:
- Description (2–3 lines):
- Language for docs, feat/task content and commits: (harness files and code identifiers stay English)

## Stack
- Language(s) / runtime:
- Framework(s):
- Database / external services:

## Commands (agents ONLY use these)
| Action | Command |
|--------|---------|
| Install dependencies | |
| Unit tests (all) | |
| Unit tests (one file) | |
| Integration / flow tests | |
| Lint / format | |
| Type-check / build | |
| Harness guardian | `.mharness/bin/mh check` |
| Start DEV instance | |
| Stop DEV instance | |
| DEV base URL | |

## Code structure
- Source folders: `config.toml` → `code_roots`
- Test folders / co-location:
- Test naming convention:

## Conventions
- Style / linters:
- Errors / logging:
- Architecture rules (layers, forbidden dependencies):
- Inherited from a previous harness (onboarding): N/A — none

## Secrets and safety
- Never read/write `.env*`, keys or credentials. Flows use test data/fixtures.
- Destructive actions (deleting data, force-push, prod migrations): forbidden without explicit user confirmation.
