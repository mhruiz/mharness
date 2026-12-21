# Ambiguity and questions to the user

## Rule
> **No plan — and no implementation — while something is ambiguous or missing.**

## Ambiguity gate (planner checklist; all ✅)
- [ ] Clear **objective** and **observable outcome**?
- [ ] Clear **scope** and what is **out**?
- [ ] Inputs, outputs, formats, errors and edge cases defined?
- [ ] Design choices with several reasonable options **chosen by the user**?
- [ ] Needed data/credentials/environments identified (without reading secrets)?
- [ ] Compatible with existing modules, ADRs and `user-rules/`?
- [ ] Needs **flow** tests? If yes: flow, environment and criterion (positive/negative/both) confirmed?
- [ ] Performance, security, permissions, i18n, migrations: relevant and resolved, or explicitly discarded?
- [ ] Each task has concrete tests and empty *Open questions*?
- [ ] **Everything the user said is written** in FEAT/task/goal files (`roles/planner.md` → write-down rule)?

## How to ask
1. **Group** doubts (max ~3 per batch), ordered by impact.
2. Reasonable options → **2–4 closed options** with your recommendation and a one-line trade-off. Use the tool's interactive
   question UI if it has one; else a numbered list. **Launched by an app** (`mh boot` says so, `MH_ASK=app`): neither of
   them, `mh ask` (below).
3. Missing information → one concrete **open question**.
4. Record every user decision in `FEAT.md` → *Decisions* (long-lived → ADR; general way of working → `mh rule add`).
5. After the answers, **rerun the checklist**. Only then plan.

## Through an app (`MH_ASK=app`)
An app (or `mh run`, which nobody watches) launched this session and shows the questions itself. All the open questions of
the batch go in **one** JSON on stdin of `mh ask` (`schemas/ask.schema.json`):
```json
{"role": "planner", "feat": "<feat-id>", "context": "what is being decided, in a line",
 "questions": [{"id": "auth", "header": "Auth", "question": "How do users sign in?", "multi": false,
                "options": [{"label": "Email + password", "description": "simplest", "recommended": true},
                            {"label": "Magic link", "description": "no passwords to store"}]}]}
```
- 1–8 questions; each understandable on its own, 2–6 options, `multi: true` when several can be chosen, the recommended
  one first (one at most when `multi` is false). Missing information with no sensible options: offer the likely answers
  anyway; the user can always **write their own** or **ask to go deeper**, the app offers both on every question.
- **The plan for the user's OK** goes in `"body"` (markdown, shown before the questions), with a question like *"Do I
  create it?"* (`Yes` recommended / `Change it`): in app mode the plan is approved this way too.
- `mh ask` prints the line to end with: `RESULT: ASK <ask-id> next=user — n question(s)`. Then stop: nothing after it.
- The answers come back as your next message (the app resumes this session): per question, what was chosen, their own
  answer, or what they want explained before deciding. Write the decisions down, explain what they asked about, and
  ask again only for what is still open.
- For the app: `mh ask list [--open]`, `mh ask show <id>`, and `mh answer <id>` with
  `{"answers": [{"id": "auth", "chosen": ["Magic link"], "other": null, "deeper": null}], "note": null}` on stdin: it checks
  every question is answered and prints the message to resume the session with. Both are logged in `local/events.jsonl`.

## Who may ask
- **Planner** (and orchestrator when stopping): directly.
- **Implementer / verifier:** never ask the user; write under `## Open questions`, `mh task block <ref> --reason "..."`. The planner asks.

## Anti-patterns
"I'll assume X" · asking what `PROJECT.md`/`MODULE.md`/ADRs/`user-rules/` already say · vague questions ("anything else?") · a wall of 15 questions.

<!-- Built with mharness v0.7.7 -->
