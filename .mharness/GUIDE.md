# GUIDE — how to work with mharness (for humans)

> Agents: this guide is explained by the **librarian** (`roles/librarian.md`): simply, in the language the user wrote in,
> adapted to where the project is now (`mh status`, `mh next`). Short, friendly, concrete, no jargon dump.
> Offer the next concrete step at the end.

## The idea in one paragraph
Instead of one long chat that forgets things, work is split among **roles** that pass a baton through files.
Each role is a **fresh chat** that reads what it needs from the repo, does one job, writes the result down and stops.
Nothing depends on chat memory: if it is written, it exists; if not, it does not.

## The roles
| Role | What it does | You talk to it when… |
|------|--------------|----------------------|
| **Planner** | Turns ideas into goals, feats and tasks with clear specs and tests. Asks you everything ambiguous. | you have an idea, a change, a bug, or a doubt about the plan |
| **Implementer** | Codes one task with TDD (test first, then code), one commit per step. Two tiers: the planner marks each task **low** (simple, a cheaper model) or **high** (needs reasoning) and tells you; you can change it. | a task is ready |
| **Verifier** | Independent judge: runs the tests, checks nothing is missing or extra. Says OK or KO with feedback. | a task was implemented |
| **Maintainer** | Closes a finished feat: tidies ticks, maps and docs. Cheap model. | a feat passed its final check |
| **Orchestrator** | Runs implementer → verifier → … for you with subagents, one at a time, and stops when it needs you. | you are used to the flow |
| **Secretary** | Reads big things for the others and summarizes them. Cheap model. Others call it, not you. | rarely directly |
| **Librarian** | Answers your questions and changes nothing: how this works, how a module works or why it was done so, where we are. Cheap model. | you want to understand, not change |

## Words you will see
- **Goal:** a big outcome (weeks/months). **Feat:** a coherent deliverable inside a goal, with several **tasks**.
- **Sketch feat:** a future feat noted roughly, detailed only when it is next (plans change on the way).
- **Roadmap:** the ordered list of goals and feats (`.mharness_progress/roadmap/ROADMAP.md`).
- **Sealed task:** a task the verifier accepted (`done`). **It never changes again.** To correct something in it:
  - the feat is still open → ask the planner for a **new task in the same feat**;
  - the feat is already closed → ask the planner for a **new feat** that fixes it.
- **KO:** the verifier rejected the task with concrete feedback; the implementer redoes it. After too many KOs the planner rethinks the task.
- **Green means something:** a task is not handed over nor accepted while the guardian or the project's tests fail (the
  command that runs them is a setting: `mh config project.test_command "…"`). Nobody has to remember to run them.
- **Blocked:** a task or feat cannot go on (unclear spec, a decision only you can take…). You fix it **with the planner**: it finds
  the cause and, if it can happen again, adds a rule or a **project check** (a script the guardian runs: lint, orphan imports…).

## A good path to start
1. **Share the big picture.** In a new chat: *"I want to build X. Long term I would like Y and Z."* The planner turns it
   into a **goal** with **sketch feats** (a roadmap), asking you questions. Rough ideas are welcome. It always **shows you
   its plan in the chat** and waits for your OK before creating anything; its questions come with options and its
   recommendation first (in an app that launched it, in the app's own panel).
2. **Detail the first steps.** *"Plan the 2–3 most important feats of that roadmap."* The planner details them into tasks
   with tests and asks what is unclear. Answer freely: everything you say gets written into the plan files.
3. **Drive by hand for a while**, to see how it works. Each step in a **new chat**:
   - *"act as implementer of feat-main-001-xxxxxxxx/T01"*
   - then *"act as verifier of feat-main-001-xxxxxxxx/T01"*
   - repeat with T02, T03… Not sure what comes next? Ask any chat *"what's next?"* (it runs `mh next`).
4. **When it feels natural, automate:** *"act as orchestrator of feat-main-001-xxxxxxxx"*. It launches implementer and verifier
   for each task and stops to ask you only when something is blocked or unclear. (Claude Code: see *Starting a chat* below.)
5. When a feat ends, `mh feat done <feat> --commit` closes it (`mh run` and the orchestrator run it for you). The
   **maintainer** only appears when that automatic closeout finds something to fix. Then back to the planner for the next feats.

## Say how you like things done
You set the style. Say it any time, to any role, in plain words:
*"always document endpoints in docs/openapi.yml"*, *"tests with real database, no mocks"*, *"verifier: always run the e2e suite"*,
*"commit messages in Spanish"*, *"ask me before adding dependencies"*.
It is written in `.mharness_extensions/user-rules/` (`all.md`, or the file of the role it concerns) and every future chat follows it. Only the harness's
basic rules (tests first, verification, sealed tasks…) cannot be overridden.
Every agent reads these rules at every start, so they are kept **few and general** (a limit per file).
The planner proposes the text and asks you before adding one; when a rule on the topic exists it widens that one
instead. Things that concern a single feat are written in that feat, not here. See them with `mh rule list`.

## Starting a chat (and spending fewer tokens)
How you open a chat depends on your tool. `mh launch <role>` (`orchestrator`, `planner`, `librarian`…) prints the
exact way for this project; any chat can run it for you (*"how do I start the orchestrator?"*).
- **Codex, Antigravity, OpenCode, Cursor…:** open a new chat and send the phrase: *"act as orchestrator of feat-…"*.
- **Claude Code:** start the chat **as the role**, from a terminal:
  `claude --agent mh-orchestrator --model haiku "act as orchestrator of feat-…"`.
  It is a normal chat (you can talk to it) and it begins with that phrase at once; leave the phrase out
  (`claude --agent mh-planner`) and it waits for your first message.
  Why: most of what a chat costs is fixed, the tool's own instructions and tool list, sent again on every step.
  A plain `claude` chat carries all of it (tens of thousands of tokens before it reads anything); a chat started as the role
  carries a short tool list and starts at about a third. *"act as …"* in a plain `claude` chat still works, it just
  costs more: the agents it launches are lean, its own chat is not.
  Needs `mh install --agents` once (it writes `.claude/agents/mh-<role>.md`); `mh launch` tells you when it is missing.
- **Claude Code, a whole feat, hands off:** `.mharness/bin/mh run --feat feat-…` in a terminal. It is the orchestrator
  as a plain command: it asks what is next, starts that role, waits, and goes on until the feat is done or something
  needs you. It spends no tokens of its own, prints one line per step with its cost, and if it stops for any reason
  (a question for you, your usage limit) you run it again and it continues. You cannot chat with it; when it stops it
  tells you what to paste into a planner chat. `--verbose` shows what starts and what the agent is doing as it happens;
  `--max-cost 5` stops it once 5 $ are spent (also `limits.run_max_cost_usd`).
  To stop it, Ctrl+C (or `mh run --stop` from another terminal): it waits for the agent at work, so nothing is left half
  done; Ctrl+C again (or `--stop --now`) ends the agent at once. An agent cut off half way (that, your usage limit, a power
  cut) may leave uncommitted changes: `mh run --continue` has the next agent review and finish them, `mh run --set-aside`
  puts them in a git stash and does the step again. What was already committed is never touched, and
  files you changed after the cut are not taken for the agent's: it asks you to commit or stash those first.
  A provider's quota is spent and you have another? `mh run --continue --tool agy` goes on with it. To have it go on by
  itself, give the order you prefer: `mh config run.fallback '["agy", "opencode"]' --global` (or without `--global`, only
  for this project): it takes the first with quota left, the next one only when that one runs out too.
  It can launch Antigravity or OpenCode instead (`mh config run.tool '"agy"'`, or one role with its model:
  `mh config run.verifier '"agy:gemini-4-neon-high"'`). An agent that ends without its `RESULT` line, is refused a tool,
  hangs past `limits.run_launch_timeout_min` or would share the folder with another writing agent stops the run, and it
  says which.
- **Who is working, and did anything die?** `mh sessions`. Every agent that starts as a role is recorded (role, tool,
  model, folder); `mh next` and `mh status` warn first of one that died without doing anything, left changes without
  committing them, or shows no sign of work for `limits.session_stall_min` minutes. Two agents that write never share a
  folder: the second one is told to stop; give it its own with `mh worktree new`. What tells a dead agent is its
  process id, found among the parents of `mh boot` (Linux, macOS) or given by an app that launched the agent
  (`MH_AGENT_PID`): without one (Windows, an `mh boot` typed by hand) a session blocks nobody, is never reported
  lost and ends as `unknown` after 12 hours.

When the orchestrator stops it prints a few lines and the phrase to paste into a planner chat. It does not explain the
problem: the planner reads it from the files, with you.

## The three folders
`.mharness/` is the engine: nobody edits it, an upgrade replaces it. What **you** decide (settings, commands, preferences,
checks, skills) is in `.mharness_extensions/`. What has been done and what is left is in `.mharness_progress/`.
Want to know or change a setting? `mh config`, `mh config limits.max_ko_rounds 4`. A project with a lot of code and no
`MODULE.md` yet starts green anyway: the folders that still owe one are written down once and the list only shrinks
(`mh modules relaxed`). A new version of mharness?
`/path/to/new/.mharness/bin/mh upgrade --into .`, or ask any agent to do it with you.

## Branches, your own names, several feats at once
- **Each request gets its branch.** The planner shows it in its plan (`feat/<title>` from the main branch, or the branch
  you are on) and creates it once you say OK. Name another if you like; a later request can go on the same branch.
  Never want branches? `mh config ids.branch none`.
- **Your names.** Do you name work after your tickets? `mh config ids.feat "feat-{ref}-{num}"` and the planner asks you
  for the ticket (`--ref PROJ-42` → `feat-PROJ-42-007`); the same for goals and branches (`ids.goal`, `ids.branch`). For
  anything a template cannot do, a small script of yours decides the names (`ids.script`, `protocols/commits-and-ids.md`).
- **Several feats at once:** `mh worktree new <branch>` gives a branch its own folder next to the project, with the
  untracked files it needs (`mh config worktrees.copy '[".env"]'`) and a setup command (`worktrees.setup`); open a chat
  there. `mh worktree list` shows them, `mh worktree finish <branch>` merges it back into the
  main branch and removes the folder; `mh worktree rm <branch>` only removes one (it refuses while work would be lost).
  Each feat keeps its progress in its own file, so merging two branches does not conflict.

## Procedures the agents repeat (skills)
Something they must do the same way every time (load the test data, regenerate the fixtures)? Tell the planner *"propose a
skill for it"*: what for, when, and how you will know that it works. Another planner chat plans it like any other work, and
it is usable once the verifier has tried it. Each agent only gets the skills of its task (the planner tells you) or of the
step it is doing (e.g. closing a feat). Skills you already have (e.g. in `.claude/skills/`) are kept, not lost.

## Handy phrases
- *"how does this work?"* / *"where are we?"* / *"how many feats are left?"* / *"how does the auth module work?"* (the librarian answers)
- *"what's next?"*
- *"add to the roadmap: …"* (a sketch feat) · *"detail the next feat"* · *"this task is wrong: …"* (planner fixes the plan)
- *"from now on, …"* (a new preference)

<!-- Built with mharness v0.7.7 -->
