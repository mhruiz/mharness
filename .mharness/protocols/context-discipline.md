# Context discipline and turn economy

You are a new instance: **get the minimum context and act.** Every tool call is a turn; every turn resends the whole
conversation. Fewer, fuller calls = fewer tokens.

## Turn economy
- **Batch, but bounded:** one shell call with `;`/`&&` instead of several — of searches and **ranges**, never of whole
  big files. Every byte a call returns is resent on every later turn: `cat a b c` of three 600-line files costs more
  than the turns it saves. A file over `limits.read_threshold_lines` (300): map it first (`rg -n '<symbol>|fn |class '`
  or the outline boot gives for a `MODULE.md`), then read the ranges you need. Small files: whole is fine.
- **Ask `mh`, don't search:** `mh status --paths` gives feat, task, open points, `planned` commits, files to read
  (nearest `MODULE.md` of every path the task cites) and the feat's state file
  (`feat.json`). Never grep the state or PROGRESS files to find where to write: `mh` writes.
- **Chain the routine:** tick + commit in one call; verdict + guardian + commit in one call (`cli.md`).
- **Read ranges** of big files (`sed -n 120,180p`; PowerShell: `Get-Content f | Select-Object -Skip 119 -First 61`), not whole files.
- **Use your shell's syntax** (`AGENTS.md` §6): examples are POSIX; never assume bash on Windows.
- Run the test command once with all targets rather than per file, unless debugging one failure. Keep its output
  short (quiet flags, failures only: `| tail -n 40`); `git diff --stat` before any full diff.

## Reading order
1. `AGENTS.md`, then `mh boot <role>`: status + manual + your user rules + `LOCAL.md` + (implementer, verifier) the task
   and its points, in one call. `AGENTS.md` already in your context (Claude Code
   loads it by itself)? Do not read it again. A tool that does not load it: `mh boot <role> --rules` prints §5.
2. The MODULE.md files boot lists: whole when small; with an **outline** (section → line range) when big — read only
   the sections the task touches.
3. `PROJECT.md` when you need commands. `PROJECT_MAP.md` only to locate something new.
4. Code: only files you will touch and their tests; direct dependencies if needed.

## Forbidden
Walking the whole repo · reading sealed feats "out of curiosity" · rereading what you already have.

## When to call the secretary
Expected reading > `limits.read_threshold_lines` (default 300) · long KO history, big diffs, long logs ·
"where is X?" not solved by `PROJECT_MAP.md`. Give it: concrete question + paths + max lines.

## When you finish
Leave the state **self-sufficient**: the next agent continues from files only, never from your conversation.
Discovered something about this machine (paths, ports, how to run)? `mh local add "..."`.

<!-- Built with mharness v0.7.7 -->
