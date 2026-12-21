#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""check_harness.py — mharness deterministic guardian (also the shared library of `mh`).

Validates the harness invariants without trusting the LLM to respect them.

Usage (prefer `.mharness/bin/mh check ...`):
  check_harness.py                     # full checks
  check_harness.py --base origin/main  # + immutability of sealed work against a base ref
  check_harness.py --no-git --strict   # skip git checks; warnings count as errors
  check_harness.py --checks all        # + every project check in .mharness_extensions/checks/ (default: fast only;
                                       #   `--base` and `mh check` imply all; `none` skips them)

Exit: 0 = OK · 1 = violations · 2 = environment/usage error.
No mandatory dependencies. If `jsonschema` is importable (e.g. `uv run --with jsonschema`),
the formal schema is validated too. What it checks: .mharness/protocols/guardian.md
"""
from __future__ import annotations

import argparse
import difflib
import errno
import fnmatch
import hashlib
import json
import os
import re
import shutil
import string
import subprocess
import sys
import time
import tomllib
from pathlib import Path

# The three folders of the harness. Their names are written here and nowhere else in the code.
H = ".mharness"                  # the engine: what mharness ships, the same in every project. Read-only
X = ".mharness_extensions"       # how THIS project works: configuration, rules, checks, skills
D = ".mharness_progress"         # what was done and what is left: state, feats, roadmap, decisions
FORMAT = 4                       # shape of the data in D; state.json carries the same number as schema_version
EXT_API = 1                      # contract of the files in X (protocols/extensions.md)
ROOT_DEFAULT = Path(__file__).resolve().parents[2]

TASK_STATUS = {"todo", "in_progress", "in_verification", "done", "blocked", "cancelled"}
FEAT_STATUS = {"sketch", "planned", "in_progress", "closing", "done", "blocked", "cancelled"}
GOAL_STATUS = {"active", "done", "dropped"}
ROLES = {"planner", "implementer", "verifier", "maintainer", "user", "none"}
PROMPT_ROLES = ("planner", "implementer", "verifier", "orchestrator", "maintainer", "secretary", "librarian")
STARTED = {"in_progress", "in_verification", "done"}
TIERS = ("low", "high")  # implementer tiers: models.implementer_low / models.implementer_high
MODULE_NEAR = 0.9  # a MODULE.md at this share of limits.module_md_max_kb gets a guardian warning: trim it before a task hits the limit
PYCACHE_IGNORE = ".mharness/bin/__pycache__/"  # .gitignore line: bytecode of the engine, if anything ever imports it
KINDS = ("code", "docs", "chore")  # task kinds: code = TDD with unit tests; docs/chore = no code, proven by executable checks

FEAT_ID_RE = re.compile(r"^feat-(?P<branch>[A-Za-z0-9._-]+)-(?P<num>[0-9]{3,})-(?P<hex>[0-9a-f]{8})$")
GOAL_ID_RE = re.compile(r"^goal-(?P<num>[0-9]{3,})-[a-z0-9]+(?:-[a-z0-9]+)*$")
# Any id mharness accepts: the built-in scheme above, or one made by the project's [ids] template or script.
ID_TAIL = r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*"     # no trailing dot: "… feat-x." ends a sentence
ANY_FEAT_RE = re.compile(rf"^feat-{ID_TAIL}$")
ANY_GOAL_RE = re.compile(rf"^goal-{ID_TAIL}$")
ID_MAX = 80
ID_FIELDS = ("num", "ref", "slug", "branch", "hex")  # placeholders of an [ids] template
TASK_ID_RE = re.compile(r"^T[0-9]{2,}$")
SHA_RE = re.compile(r"^[0-9a-f]{10,64}$")
POINT_RE = re.compile(r"^\s*- \[( |x|X)\]\s+(T[0-9]{2,})\.([0-9]+)\b(.*)$")
POINT_COMMIT_RE = re.compile(r"commit:\s*`?([0-9a-f]{7,64})`?")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
MARKER_RE = re.compile(r"^<!-- Built with mharness v(\d+(?:\.\d+)*) -->$")
README_RE = re.compile(r"developed with the support of .*mharness", re.I)
CHECK_NAME_RE = re.compile(r"^[0-9]{2}-[a-z0-9][a-z0-9-]*\.(py|sh)$")
CHECK_ROW_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*([A-Za-z]+)\s*\|")
CHECK_SPEEDS = ("fast", "slow")
SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SKILL_KEYS = ("name", "description", "when")  # mandatory frontmatter keys of a SKILL.md
# `when` of a skill: `task` (the planner assigns it to tasks, for the implementer and/or verifier) and/or one of these
# events = an `mh` transition (or a digest asked to the secretary); the skill reaches only the role that runs it.
SKILL_EVENTS = {"plan-record": "planner", "task-start": "implementer", "task-submit": "implementer",
                "task-ok": "verifier", "task-ko": "verifier", "feat-close": "verifier", "feat-done": "maintainer", "digest": "secretary"}
TASK_SKILL_ROLES = ("implementer", "verifier")
CHECK_OUTPUT_LINES = 20

TASK_HEADINGS = [
    "Metadata", "Methodology", "Objective", "Out of scope", "Project context", "Planning context",
    "Functional spec", "Contract", "Required unit tests", "Flow tests", "Docs impact",
    "Definition of done", "Open questions", "Verifier feedback",
]
FEAT_HEADINGS = ["Original request", "Goal and observable outcome", "Scope", "Decisions", "Task map",
                 "Feature-level flow tests"]
SKETCH_HEADINGS = ["Sketch notes"]
MODULE_HEADINGS = ["Purpose", "Business logic", "Public contract", "Downstream", "Invariants", "Tests"]
TDD_MARK = "TDD mandatory"

CODE_EXT = {
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".kt", ".rb",
    ".php", ".cs", ".c", ".cc", ".cpp", ".h", ".hpp", ".swift", ".scala", ".dart", ".vue", ".svelte",
}
DEFAULT_EXCLUDED = {
    "node_modules", "__pycache__", ".git", ".venv", "venv", "dist", "build", "target", "out",
    ".next", ".idea", ".vscode", "coverage", "test", "tests", "__tests__", "__mocks__", "fixtures",
}


# ----------------------------------------------------------------------------- paths & config

class Paths:
    """Every path of the harness in a repository."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.h, self.ext, self.data = root / H, root / X, root / D
        # engine
        self.version = self.h / "VERSION"
        self.manifest = self.h / "MANIFEST"
        self.defaults = self.h / "defaults.toml"
        self.templates = self.h / "templates"
        self.skeleton = self.h / "skeleton"
        self.stock_skills = self.h / "skills"
        self.agents_src = self.h / "AGENTS.md"
        # extensions
        self.config = self.ext / "config.toml"
        self.project = self.ext / "PROJECT.md"
        self.user_rules = self.ext / "user-rules"
        self.checks = self.ext / "checks"
        self.checks_registry = self.checks / "README.md"
        self.skills = self.ext / "skills"
        # progress
        self.format = self.data / "FORMAT"
        self.state = self.data / "state" / "state.json"
        self.progress = self.data / "state" / "PROGRESS.md"
        self.features = self.data / "features"
        self.roadmap = self.data / "roadmap" / "ROADMAP.md"
        self.goals = self.data / "roadmap" / "goals"
        self.project_map = self.data / "PROJECT_MAP.md"
        self.legacy = self.data / "legacy"
        # this machine only (git-ignored)
        self.local_dir = self.data / "local"
        self.local = self.local_dir / "LOCAL.md"
        self.scratch = self.local_dir / "scratch"
        self.runs = self.local_dir / "runs"
        self.tests_log = self.local_dir / "tests.log"

    def rel(self, p: Path) -> str:
        return p.relative_to(self.root).as_posix()

    def rules_file(self, role: str) -> Path:
        """user-rules/<role>.md; role "all" = rules shared by every role. It exists once there is a rule."""
        return self.user_rules / f"{role}.md"

    def feat_dir(self, fid: str) -> Path:
        return self.features / fid

    def installed(self) -> bool:
        """False while onboarding is pending: FORMAT is written when it ends."""
        return self.format.exists()


# name in the code -> (section, key) of defaults.toml / config.toml. [models] is read whole.
CONFIG = {
    "language": ("project", "language"), "main_branch": ("project", "main_branch"), "code_roots": ("project", "code_roots"),
    "test_command": ("project", "test_command"),
    "exclude_dirs": ("modules", "exclude_dirs"), "ignore": ("modules", "ignore"),
    "code_ext": ("modules", "extra_code_extensions"),
    "limit": ("limits", "max_ko_rounds"), "max_iterations": ("limits", "orchestrator_max_iterations"),
    "digest_lines": ("limits", "secretary_digest_lines"), "read_threshold": ("limits", "read_threshold_lines"),
    "rules_max": ("limits", "user_rules_max"), "rule_chars": ("limits", "user_rule_max_chars"),
    "module_kb": ("limits", "module_md_max_kb"), "module_outline_kb": ("limits", "module_md_outline_kb"),
    "task_points": ("limits", "task_max_points"), "task_files": ("limits", "task_max_files"),
    "resume_context_k": ("limits", "resume_max_context_k"), "resume_age_min": ("limits", "resume_max_age_min"),
    "run_max_cost": ("limits", "run_max_cost_usd"),
    "session_stall_min": ("limits", "session_stall_min"), "run_launch_timeout": ("limits", "run_launch_timeout_min"),
    "check_timeout": ("checks", "timeout_seconds"), "hooks": ("hooks", "pre_commit"),
}


def config_layers(paths: Paths) -> tuple[dict, dict, list[str]]:
    """(engine defaults, the project's valid overrides, problems of config.toml: unknown keys, wrong types)."""
    base = tomllib.loads(read(paths.defaults))
    rel, own, bad = paths.rel(paths.config), {}, []
    if not paths.config.exists():
        return base, own, bad
    try:
        raw = tomllib.loads(read(paths.config))
    except tomllib.TOMLDecodeError as exc:
        return base, own, [f"{rel} is not valid TOML: {exc}"]
    near = lambda k, names: "".join(f", did you mean '{m}'?" for m in difflib.get_close_matches(k, names, 1))  # noqa: E731
    for sec, vals in raw.items():
        if sec not in base or not isinstance(vals, dict):
            bad.append(f"{rel}: unknown section or key '{sec}'{near(sec, base)} (`mh config` lists them)")
            continue
        for k, v in vals.items():
            if k not in base[sec]:
                bad.append(f"{rel}: unknown key '{k}' in [{sec}]{near(k, base[sec])} (`mh config` lists them)")
                continue
            d = base[sec][k]
            num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)  # noqa: E731
            if (num(d) and num(v)) or (type(v) is type(d) and not (isinstance(d, list) and any(not isinstance(i, str) for i in v))):
                own.setdefault(sec, {})[k] = v
            else:
                bad.append(f"{rel}: [{sec}] {k} = {v!r} has the wrong type (like {d!r})")
    return base, own, bad


def set_toml(text: str, sec: str, key: str, value: str) -> str:
    """`text` with `key = value` (already TOML) in [sec]: replaced where it is, else added at the end of the section."""
    lines = text.rstrip("\n").splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == f"[{sec}]"), None)
    if start is None:
        return "\n".join(lines + ["", f"[{sec}]", f"{key} = {value}"]).lstrip("\n") + "\n"
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"\s*\[[\w.-]+\]\s*(#|$)", lines[i])), len(lines))
    at = next((i for i in range(start + 1, end) if re.match(rf"\s*{re.escape(key)}\s*=", lines[i])), None)
    if at is None:
        while not lines[end - 1].strip():
            end -= 1
        lines.insert(end, f"{key} = {value}")
        return "\n".join(lines) + "\n"
    last, note = at, ""
    while last < end:                       # a value may take several lines
        if toml_ok("\n".join(lines[at:last + 1])):
            break
        last += 1
    if last == at:
        note = toml_comment(lines[at])
    lines[at:last + 1] = [f"{key} = {value}" + (f"  {note}" if note else "")]
    return "\n".join(lines) + "\n"


def toml_ok(text: str) -> bool:
    try:
        tomllib.loads(text)
        return True
    except tomllib.TOMLDecodeError:
        return False


def toml_comment(line: str) -> str:
    """The trailing comment of a TOML line ("" when the '#' is inside a string)."""
    return next((line[m.start():] for m in re.finditer("#", line) if toml_ok(line[:m.start()])), "")


def load_config(paths: Paths) -> dict:
    """Effective configuration: `.mharness/defaults.toml`, then what the project changes in its config.toml."""
    base, own, _ = config_layers(paths)
    raw = {sec: {**vals, **own.get(sec, {})} for sec, vals in base.items()}
    later = {"session_stall_min": 30, "run_launch_timeout": 60}     # keys newer than an old engine's defaults.toml
    cfg = {name: raw[sec][key] if key in raw.get(sec, {}) else later[name] for name, (sec, key) in CONFIG.items()}
    cfg["models"] = raw["models"]
    # sections newer than v0.6.2: an upgrade's dry run still reads the old engine's defaults.toml
    cfg["ids"] = {"feat": "", "goal": "", "branch": "feat/{slug}", "script": ""} | raw.get("ids", {})
    cfg["worktrees"] = {"dir": "../{repo}.worktrees/{branch}", "copy": [], "setup": ""} | raw.get("worktrees", {})
    cfg["run"] = {"tool": "claude", "implementer": "", "verifier": "", "maintainer": "", "fallback": []} | raw.get("run", {})
    cfg["code_roots"] = [norm_path(p) for p in cfg["code_roots"]]
    cfg["ignore"] = [split_reason(x)[0] for x in cfg["ignore"]]
    cfg["exclude_dirs"] = DEFAULT_EXCLUDED | {split_reason(x)[0] for x in cfg["exclude_dirs"]}
    cfg["code_ext"] = CODE_EXT | {e if e.startswith(".") else "." + e for e in cfg["code_ext"]}
    return cfg


def ids_script(paths: Paths, cfg: dict) -> Path | None:
    s = cfg["ids"]["script"].strip()
    return (paths.ext / s) if s else None


def ids_problems(paths: Paths, cfg: dict) -> list[str]:
    """What is wrong in [ids]: a template with an unknown placeholder, a script that is missing or outside the extensions."""
    out, rel = [], paths.rel(paths.config)
    for kind in ("feat", "goal", "branch"):
        t = cfg["ids"][kind]
        if not t or (kind == "branch" and t == "none"):
            continue
        try:
            names = {f for _, f, _, _ in string.Formatter().parse(t) if f is not None}
        except ValueError as exc:
            out.append(f"{rel}: [ids] {kind} = {t!r} is not a valid template ({exc})")
            continue
        unknown = sorted(names - set(ID_FIELDS))
        if unknown:
            out.append(f"{rel}: [ids] {kind} uses {', '.join('{' + u + '}' for u in unknown)}: "
                       f"known ones are {', '.join('{' + f + '}' for f in ID_FIELDS)}")
        if kind != "branch" and not t.startswith(f"{kind}-"):
            out.append(f"{rel}: [ids] {kind} = {t!r} must start with '{kind}-'")
    sp = ids_script(paths, cfg)
    if sp is not None:
        if not sp.resolve().is_relative_to(paths.ext.resolve()):
            out.append(f"{rel}: [ids] script must be a file inside {X}/ (protocols/extensions.md)")
        elif not sp.is_file():
            out.append(f"{rel}: [ids] script {paths.rel(sp)} does not exist")
    return out


def split_reason(entry: str) -> tuple[str, str]:
    """An entry of `ignore` or `exclude_dirs`: "src/gen/** # generated by protoc" -> (glob, why)."""
    what, _, why = entry.partition(" #")
    return what.strip(), why.strip()


def relaxations(paths: Paths) -> list[tuple[str, str, str]]:
    """(setting, glob or folder name, why) of what the project leaves out of the MODULE.md rule."""
    own = config_layers(paths)[1].get("modules", {})
    return [(k, *split_reason(x)) for k in ("ignore", "exclude_dirs") for x in own.get(k, [])]


# ----------------------------------------------------------------------------- engine integrity and data format

def engine_files(h: Path) -> list[str]:
    """Files of an engine folder, as the MANIFEST lists them (bytecode left out)."""
    return sorted(p.relative_to(h).as_posix() for p in h.rglob("*") if p.is_file() and p.name != "MANIFEST"
                  and "__pycache__" not in p.parts and p.suffix != ".pyc")


def file_hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()   # the same on a CRLF checkout


def read_manifest(h: Path) -> dict[str, str]:
    """{path: hash} of the engine in folder `h`; empty when it has no MANIFEST (older than v0.6)."""
    f = h / "MANIFEST"
    return {rel: sha for sha, _, rel in (l.partition("  ") for l in read(f).splitlines()) if rel} if f.exists() else {}


def engine_problems(h: Path, hidden: set[str] = frozenset()) -> list[str]:
    """What differs between an engine folder and its MANIFEST. `hidden`: git-ignored files, not worth a word."""
    want = read_manifest(h)
    if not want:
        return [f"{h.name}/MANIFEST is missing: the engine was not copied whole"]
    have = [f for f in engine_files(h) if f not in hidden]
    out = [f"{h.name}/{f}: missing, the engine was not copied whole" for f in want if not (h / f).exists()]
    out += [f"{h.name}/{f}: not a file of this engine (left from another version, or yours: that goes in {X}/)"
            for f in have if f not in want]
    out += [f"{h.name}/{f}: edited. The engine is the same in every project; what is yours goes in {X}/ (protocols/extensions.md)"
            for f in have if f in want and file_hash(h / f) != want[f]]
    return out


def version_key(v: str) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", v)]


def read_format(paths: Paths) -> dict | None:
    """FORMAT as {format, engine, extensions_api}; None when the harness is not installed here."""
    if not paths.format.exists():
        return None
    try:
        raw = tomllib.loads(read(paths.format))
    except tomllib.TOMLDecodeError:
        raw = {}
    return {"format": int(raw.get("format", 0)), "engine": str(raw.get("engine", "0")), "extensions_api": int(raw.get("extensions_api", 0))}


def write_format(paths: Paths) -> None:
    paths.format.parent.mkdir(parents=True, exist_ok=True)
    paths.format.write_text("# Written by `mh`. Which shape this data has, and the last engine that wrote it.\n"
                            f'format = {FORMAT}\nengine = "{harness_version(paths)}"\nextensions_api = {EXT_API}\n',
                            encoding="utf-8", newline="\n")


OLD_STATE = f"{H}/state/state.json"   # v0.2 to v0.5 kept the data inside the engine folder


def data_problem(paths: Paths, git: Git) -> tuple[str, str] | None:
    """(kind, what to do) when this engine must not work on this data; None = fine.
    kind: lost (the old data was deleted with the engine) · old (not migrated) · none (not installed) ·
    newer / older (another format) · engine (same format, another version: reading is fine)."""
    f, v = read_format(paths), harness_version(paths)
    if f is None:
        if (paths.root / OLD_STATE).exists():
            return "old", (f"this project keeps its data inside {H}/ (mharness v0.5 or earlier). With its own engine in place "
                           f"(`git restore {H}`), run the new one from outside: `/path/to/new/{H}/bin/mh upgrade --into .`")
        if git.ok and not paths.data.exists() and not (paths.root / ".mharness-source").exists():
            if git.run("cat-file", "-e", f"HEAD:./{paths.rel(paths.format)}").returncode == 0:
                return "lost", f"{D}/ is in git but not on disk: `git restore {D}`"
            src = "" if git.run("cat-file", "-e", f"HEAD:./{OLD_STATE}").returncode == 0 else None
            if src is None:
                gone = git.run("log", "-1", "--format=%h", "--diff-filter=D", "--", OLD_STATE).stdout.strip()
                src = f" --source {gone}^" if gone else None
            if src is not None:
                return "lost", (f"the data of this project was inside {H}/ and is no longer on disk. It is still in git. Get it "
                                f"back: `git restore{src} {H}`, then `/path/to/new/{H}/bin/mh upgrade --into .`")
        return "none", "mharness is not installed here: follow BOOTSTRAP.md (`mh init` creates its folders)"
    if f["format"] > FORMAT or (f["format"] == FORMAT and version_key(f["engine"]) > version_key(v)):
        return "newer" if f["format"] > FORMAT else "engine", (
            f"the engine (v{v}) is older than the one that wrote the data (v{f['engine']}): put that one, or a newer one, in {H}/")
    if f["format"] < FORMAT:
        return "older", f"the data has format {f['format']}, this engine writes {FORMAT}: run `mh upgrade`"
    if f["engine"] != v:
        return "engine", f"the engine is v{v} and the data was written by v{f['engine']}: run `mh upgrade`"
    return None


def is_ignored(rel: str, globs: list[str]) -> bool:
    for g in globs:
        g = g.rstrip("/")
        if g.endswith("/**"):
            base = g[:-3]
            if rel == base or rel.startswith(base + "/"):
                return True
        elif fnmatch.fnmatch(rel, g) or rel == g or rel.startswith(g + "/"):
            return True
    return False


# ----------------------------------------------------------------------------- report & git

class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.note = ""                   # said next to the OK

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


class Git:
    def __init__(self, root: Path, enabled: bool = True) -> None:
        self.root = root
        self.ok = False
        if enabled:
            try:
                r = self.run("rev-parse", "--is-inside-work-tree")
                self.ok = r.returncode == 0 and r.stdout.strip() == "true"
            except FileNotFoundError:
                self.ok = False

    def run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True)

    def commit_exists(self, h: str) -> bool:
        return self.run("cat-file", "-e", f"{h}^{{commit}}").returncode == 0

    def is_ancestor(self, a: str, b: str) -> bool:
        return self.run("merge-base", "--is-ancestor", a, b).returncode == 0

    def show(self, ref: str, rel_path: str) -> str | None:
        r = self.run("show", f"{ref}:./{rel_path}")
        return r.stdout if r.returncode == 0 else None

    def prefix(self) -> str:
        """Path of this folder inside its git repository ("" when it is the top)."""
        return self.run("rev-parse", "--show-prefix").stdout.strip()

    def head(self, short: int = 10) -> str | None:
        r = self.run("rev-parse", f"--short={short}", "HEAD")
        return r.stdout.strip() if r.returncode == 0 else None

    def branch(self) -> str | None:
        r = self.run("rev-parse", "--abbrev-ref", "HEAD")
        return r.stdout.strip() if r.returncode == 0 else None

    def cat_files(self, ref: str, names: list[str]) -> dict[str, str]:
        """{name: text} of files at `ref` (names from the top of the repository), in one git call."""
        if not names:
            return {}
        r = subprocess.run(["git", "-C", str(self.root), "cat-file", "--batch"], capture_output=True,
                           input="".join(f"{ref}:{n}\n" for n in names).encode())
        out, buf, i = {}, r.stdout, 0
        for n in names:
            nl = buf.index(b"\n", i)
            head = buf[i:nl].split()
            if len(head) < 3 or head[1] != b"blob":
                i = nl + 1
                continue
            size = int(head[2])
            out[n] = buf[nl + 1:nl + 1 + size].decode("utf-8", "replace")
            i = nl + 1 + size + 1
        return out


# ----------------------------------------------------------------------------- text helpers

def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def split_sections(text: str) -> dict[str, str]:
    """Level-2 ('## ') sections, ignoring HTML comments."""
    text = COMMENT_RE.sub("", text)
    secs: dict[str, str] = {}
    cur: str | None = None
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*\S)\s*$", line)
        if m:
            if cur is not None:
                secs[cur] = "\n".join(buf)
            cur, buf = m.group(1), []
        else:
            buf.append(line)
    if cur is not None:
        secs[cur] = "\n".join(buf)
    return secs


LIVING = ("metadata", "open questions", "out-of-scope observations", "scope extensions", "verifier feedback")


def asked(text: str) -> dict[str, str]:
    """What a task file asks for, by section: everything but the parts that live while it is worked on (and the ticks and
    spacing of the rest). Of the metadata, only files_owned: `mh` writes the others."""
    out: dict[str, list[str]] = {}
    cur = "title"
    for line in text.splitlines():
        if line.startswith("## "):
            cur = line[3:].strip()
        if not MARKER_RE.match(line.strip()):
            out.setdefault(cur, []).append(line)
    secs = {k: " ".join(re.sub(r"\[[xX]\]", "[ ]", "\n".join(v)).split()) for k, v in out.items() if not k.lower().startswith(LIVING)}
    return {**secs, "files_owned": " ".join(sorted(owned_patterns(text)[0]))}


def asked_hash(text: str) -> str:
    return hashlib.sha256(json.dumps(asked(text), sort_keys=True).encode()).hexdigest()[:12]


def get_section(secs: dict[str, str], prefix: str) -> str | None:
    for k, v in secs.items():
        if k.lower().startswith(prefix.lower()):
            return v
    return None


def table_rows(body: str) -> list[list[str]]:
    rows = []
    for line in body.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows


def norm_path(p: str) -> str:
    p = p.strip().strip("`").strip()
    p = re.sub(r"^\./", "", p)
    return p.rstrip("/")


def split_items(raw: str) -> list[str]:
    out = []
    for it in re.split(r"[,;]", raw):
        it = it.strip().strip("`").strip()
        if not it or it[0] in "<{" or it in {"—", "-", "–"}:
            continue
        out.append(norm_path(it))
    return out


def unresolved_questions(body: str) -> list[str]:
    ok_line = re.compile(r"^[-*]?\s*(none|n/a|—|-)?\.?$", re.I)
    pending = []
    for line in body.splitlines():
        s = line.strip()
        if not s or ok_line.match(s):
            continue
        if s.lstrip("-* ").startswith(("✅", "~~")):
            continue
        pending.append(s)
    return pending


# ----------------------------------------------------------------------------- markers

def harness_version(paths: Paths) -> str:
    return read(paths.version).strip() if paths.version.exists() else "0.0"


def task_tier(t: dict) -> tuple[str, str]:
    """(effective implementer tier, why). Missing = high. A low task goes high from KO round 2 on (ko_count >= 1), except
    after a first KO the verifier judged a small fix (`mh task ko --fix low`): one more round on the low model."""
    planned = t.get("tier") or "high"
    ko = t.get("ko_count", 0)
    if planned == "low" and ko == 1 and t.get("ko_fix") == "low":
        return "low", "low task, first KO judged a small fix"
    if planned == "low" and ko >= 1:
        return "high", "low task escalated after a KO"
    return planned, "set by the planner" if t.get("tier") else "default"


def implementer_model(models: dict, tier: str) -> str:
    """models.implementer_<tier>, falling back to models.implementer (empty = inherit the session model)."""
    return models.get(f"implementer_{tier}") or models.get("implementer", "")


def config_dir(env, system: str) -> Path:
    """The user's mharness folder (the registry of projects): MHARNESS_CONFIG_DIR, else the system's place for settings —
    $XDG_CONFIG_HOME or ~/.config on Linux, ~/Library/Application Support on macOS, %APPDATA% on Windows."""
    if env.get("MHARNESS_CONFIG_DIR"):
        return Path(env["MHARNESS_CONFIG_DIR"])
    if system == "darwin":
        return Path.home() / "Library" / "Application Support" / "mharness"
    if system == "win32" and env.get("APPDATA"):
        return Path(env["APPDATA"]) / "mharness"
    return Path(env.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "mharness"


def marker(paths: Paths) -> str:
    return f"<!-- Built with mharness v{harness_version(paths)} -->"


def last_line(text: str) -> str:
    for line in reversed(text.splitlines()):
        if line.strip():
            return line.strip()
    return ""


def with_marker(text: str, mark: str) -> str:
    """Return text ending with exactly one marker line (replaces an existing one)."""
    return without_marker(text) + "\n" + mark + "\n"


def without_marker(text: str) -> str:
    lines = text.rstrip("\n").splitlines()
    while lines and (not lines[-1].strip() or MARKER_RE.match(lines[-1].strip())):
        lines.pop()
    return "\n".join(lines) + "\n"


def insert_before_marker(text: str, block: str) -> str:
    """Append `block` at the end of the document body; files written before v0.6 keep their marker as last line."""
    lines = text.rstrip("\n").splitlines()
    tail: list[str] = []
    while lines and (not lines[-1].strip() or MARKER_RE.match(lines[-1].strip())):
        tail.insert(0, lines.pop())
    mark = next((t for t in tail if MARKER_RE.match(t.strip())), None)
    body = "\n".join(lines).rstrip("\n") + "\n" + block.rstrip("\n") + "\n"
    return body + ("\n" + mark + "\n" if mark else "")


# ----------------------------------------------------------------------------- state

# The state lives in one file per feat and per goal, so that two branches that move different feats never touch the same
# file: features/<feat-id>/feat.json, roadmap/goals/<goal-id>.json. state/state.json keeps what belongs to the whole
# project (schema_version, module_debt, sketch_skills). In memory it is one dict, as before: {"features", "goals", ...};
# a goal's "feats" (its roadmap order) is worked out from each feat's goal, number and "after".

def feat_file(paths: Paths, fid: str) -> Path:
    return paths.feat_dir(fid) / "feat.json"


def goal_file(paths: Paths, gid: str) -> Path:
    return paths.goals / f"{gid}.json"


def dumps(d: dict) -> str:
    return json.dumps(d, indent=2, ensure_ascii=False) + "\n"


def _json(text: str, rel: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise json.JSONDecodeError(f"{rel}: {exc.msg}", exc.doc, exc.pos) from None


def goal_feats(data: dict, gid: str) -> list[str]:
    """Roadmap order of a goal: feats by number; one with "after" right behind that feat (the newest first)."""
    feats = data.get("features", {})
    mine = [f for f, v in feats.items() if isinstance(v, dict) and v.get("goal") == gid]
    key = lambda f: (feat_num(f, data), f)  # noqa: E731
    kids: dict[str, list[str]] = {}
    roots = []
    for f in sorted(mine, key=key):
        after = feats[f].get("after")
        (kids.setdefault(after, []) if after in mine and after != f else roots).append(f)
    out: list[str] = []

    def walk(f: str) -> None:
        if f in out:
            return
        out.append(f)
        for k in sorted(kids.get(f, []), key=key, reverse=True):
            walk(k)
    for r in roots:
        walk(r)
    out += [f for f in sorted(mine, key=key) if f not in out]        # a loop of "after": still listed
    return out


def assemble(top: dict, feats: dict, goals: dict) -> dict:
    data = {**top, "features": feats, "goals": {g: {**v, "feats": []} for g, v in goals.items() if isinstance(v, dict)}}
    for gid in data["goals"]:
        data["goals"][gid]["feats"] = goal_feats(data, gid)
    return data


def split_state(data: dict) -> tuple[dict, dict, dict]:
    top = {k: v for k, v in data.items() if k not in ("features", "goals")}
    goals = {g: {k: v for k, v in (d or {}).items() if k != "feats"} for g, d in data.get("goals", {}).items()}
    return top, data.get("features", {}), goals


def load_state_raw(paths: Paths) -> dict:
    top = _json(read(paths.state), paths.rel(paths.state))
    if not isinstance(top, dict) or "features" in top:       # format 3 and older: everything in state.json
        return top
    feats = {f.parent.name: _json(read(f), paths.rel(f)) for f in sorted(paths.features.glob("*/feat.json"))}
    goals = {g.stem: _json(read(g), paths.rel(g)) for g in sorted(paths.goals.glob("*.json"))} if paths.goals.is_dir() else {}
    return assemble(top, feats, goals)


def save_state(paths: Paths, data: dict) -> None:
    """Writes only the files whose content changes: the commit of a handoff touches the feat it moves."""
    top, feats, goals = split_state(data)
    want = {paths.state: top} | {feat_file(paths, f): v for f, v in feats.items()} | {goal_file(paths, g): v for g, v in goals.items()}
    for path, d in want.items():
        text = dumps(d)
        if not path.exists() or read(path) != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_whole(paths, path, text)


def write_whole(paths: Paths, path: Path, text: str) -> None:
    """The file whole or as it was: an agent (and the `mh` it runs) can be killed at any moment. The temporary one goes in
    local/ (git-ignored): one left behind never reaches a commit."""
    paths.local_dir.mkdir(parents=True, exist_ok=True)
    tmp = paths.local_dir / f".{path.parent.name}-{path.name}.{os.getpid()}.tmp"
    for i in range(20):
        try:
            if not tmp.exists():
                tmp.write_text(text, encoding="utf-8", newline="\n")
                if path.exists():
                    shutil.copymode(path, tmp)
            os.replace(tmp, path)
            return
        except PermissionError:             # Windows: another process is reading it
            if i == 19:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            if exc.errno != errno.EXDEV or tmp.parent == path.parent:
                raise
            tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")      # local/ is on another disk: next to the file


def state_files(paths: Paths) -> list[str]:
    """Git pathspecs of every file that holds state."""
    return [paths.rel(paths.state), f":(glob){paths.rel(paths.features)}/*/feat.json", f":(glob){paths.rel(paths.goals)}/*.json"]


def state_at_ref(paths: Paths, git: Git, ref: str) -> dict | None:
    """The state as it was committed at `ref` (any format from 3 on); None when there is none there."""
    raw = git.show(ref, paths.rel(paths.state))
    if raw is None:
        return None
    try:
        top = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(top, dict) or "features" in top:
        return top
    pre = git.prefix()
    names = git.run("ls-tree", "-r", "--name-only", "--full-tree", ref, "--",
                    f"{pre}{paths.rel(paths.features)}", f"{pre}{paths.rel(paths.goals)}").stdout.splitlines()
    want = [n for n in names if n.endswith("/feat.json") or (n.endswith(".json") and "/roadmap/goals/" in "/" + n)]
    blobs = git.cat_files(ref, want)
    feats, goals = {}, {}
    for n, text in blobs.items():
        try:
            d = json.loads(text)
        except json.JSONDecodeError:
            continue
        if n.endswith("/feat.json"):
            feats[n.split("/")[-2]] = d
        else:
            goals[n.rsplit("/", 1)[-1].removesuffix(".json")] = d
    return assemble(top, feats, goals)


def merge_states(base: dict | None, ours: dict, theirs: dict) -> dict:
    """Three-way merge of two states, feat by feat and goal by goal: the side that changed wins; both → ours."""
    base = base or {}

    def pick(o, a, b):
        return a if a == b or b == o else b if a == o else a
    o3, a3, b3 = split_state(base), split_state(ours), split_state(theirs)
    out = []
    for o, a, b in zip(o3, a3, b3):
        m = {}
        for k in list(a) + [k for k in b if k not in a]:
            v = pick(o.get(k), a.get(k), b.get(k))
            if v is not None:
                m[k] = v
        out.append(m)
    return assemble(*out)


def feat_num(fid: str, data: dict | None = None) -> int:
    """Number of a feat: the one stored in state.json, else the one in a built-in id; unknown = last."""
    n = ((data or {}).get("features", {}).get(fid) or {}).get("num")
    if isinstance(n, int) and not isinstance(n, bool):
        return n
    m = FEAT_ID_RE.match(fid)
    return int(m.group("num")) if m else 10**9


def goal_num(gid: str, data: dict | None = None) -> int:
    n = ((data or {}).get("goals", {}).get(gid) or {}).get("num")
    if isinstance(n, int) and not isinstance(n, bool):
        return n
    m = GOAL_ID_RE.match(gid)
    return int(m.group("num")) if m else 10**9


def goal_order(data: dict) -> list[str]:
    goals = data.get("goals", {})
    return sorted(goals, key=lambda g: (goal_num(g, data), g))


def roadmap_order(data: dict) -> list[str]:
    """Feats in roadmap order: goals by id (their `feats` list order), then goal-less feats by number."""
    feats = data.get("features", {})
    seen: list[str] = []
    for gid in goal_order(data):
        for fid in data["goals"][gid].get("feats", []):
            if fid in feats and fid not in seen:
                seen.append(fid)
    rest = sorted((f for f in feats if f not in seen), key=lambda f: (feat_num(f, data), f))
    return seen + rest


def find_task_file(paths: Paths, fid: str, tid: str) -> Path | None:
    d = paths.feat_dir(fid) / "tasks"
    if not d.is_dir():
        return None
    matches = [m for m in sorted(d.glob(f"{tid}-*.md")) + sorted(d.glob(f"{tid}.md")) if not m.name.endswith(".rounds.md")]
    return matches[0] if matches else None


def rounds_file(tf: Path) -> Path:
    """Archive of a task's earlier verifier rounds: the task file keeps only the last one (`mh task ok|ko` moves them)."""
    return tf.with_name(tf.stem + ".rounds.md")


ROUND_RE = re.compile(r"^###\s*Round\s+(\d+)\b")
RULE_RE = re.compile(r"^- \*\*UR-(\d+)\*\*\s*\(([^)]*)\):\s*(.*)$")
SCOPE_HEADING = "Scope extensions"
AGENT_TOOLS = {  # Claude Code subagents (`mh install --agents`): few tools = small fixed context on every turn
    "planner": "Bash, Read, Edit, Write, Agent, AskUserQuestion, WebFetch, WebSearch",  # it checks external docs
    "implementer": "Bash, Read, Edit, Write, Monitor, TaskStop",
    "verifier": "Bash, Read, Write, Monitor, TaskStop", "maintainer": "Bash, Read, Edit, Write",
    "secretary": "Bash, Read, Write", "librarian": "Bash, Read", "orchestrator": "Bash, Agent, TaskStop",
}
AGENT_ABOUT = {
    "planner": "turns a request into feats and tasks, replans, unblocks", "implementer": "codes one task with TDD",
    "verifier": "judges one task (OK/KO) or the feat pass", "maintainer": "closes a feat", "secretary": "digests context for another role",
    "librarian": "explains the project and the harness, read-only", "orchestrator": "drives a feat by launching the other roles",
}


def agent_name(role: str) -> str:
    return f"mh-{role}"


def agents_dir(paths: Paths) -> Path:
    return paths.root / ".claude" / "agents"


def agent_file(paths: Paths, role: str) -> Path:
    return agents_dir(paths) / f"{agent_name(role)}.md"


def agent_text(paths: Paths, role: str) -> str:
    """A Claude Code subagent for a role: a short system prompt and a short tool list. The rules are not copied here:
    Claude Code puts the root AGENTS.md in every agent's context by itself (measured), and `mh boot` gives the rest."""
    mh = f"{H}/bin/mh"
    body = (f"---\nname: {agent_name(role)}\ndescription: mharness {role} — {AGENT_ABOUT[role]}. "
            f"Launched with the PROMPT line of `mh next`.\ntools: {AGENT_TOOLS[role]}\n---\n"
            f"You are the {role.upper()} of this repository, which is developed with mharness. You are a new instance "
            f"without memory: all state lives in repo files.\n\n"
            f"`AGENTS.md` is already in your context (project instructions): never read it again. Your first call, before "
            f"anything else: `{mh} boot {role}` (add `--feat <feat-id>` when your prompt names a feat). Its output is "
            f"binding: your manual, the user's rules and what to read. Do not read `{H}/roles/`: boot prints your manual. "
            f"If `AGENTS.md` is not in your context, run `{mh} boot {role} --rules` instead.\n\n"
            f"Batch commands into few calls, but bounded: searches (`rg -n`) and line ranges (`sed -n a,bp`), never `cat` of "
            f"several whole files; a file over 300 lines: find the range first. What a call returns is resent on every "
            f"later turn. " + AGENT_ENDING[role in AGENT_TALKS_TO_USER] + "\n")
    return with_marker(body, marker(paths))


# planner and librarian talk to a person; the orchestrator's manual defines its own report; the rest are launched
AGENT_TALKS_TO_USER = ("planner", "librarian", "orchestrator")
AGENT_ENDING = {
    False: ("Write your findings to the files the manual names, never to your final message. Your final message is "
            "**exactly one line and nothing else** — no summary before it, no list after it: "
            "`RESULT: OK|KO|BLOCKED <ref> next=<role> — <note of at most 15 words>`. Whoever launched you reads only that "
            "line; everything else you write there is paid for and thrown away."),
    True: ("You talk to a person: answer them in their language, in full. Questions for them go **in your message**, "
           "never only in a file. End as your manual says (its report, or a last line "
           "`RESULT: OK|KO|BLOCKED <ref> next=<role> — <short note>`)."),
}


def installed_agents(paths: Paths) -> list[str]:
    return [r for r in PROMPT_ROLES if agent_file(paths, r).exists()]


def user_rules(paths: Paths, role: str) -> list[tuple[int, str, str]]:
    """(number, dates, text) of every rule in user-rules/<role>.md."""
    f = paths.rules_file(role)
    return [(int(m.group(1)), m.group(2), m.group(3)) for m in map(RULE_RE.match, read(f).splitlines()) if m] if f.exists() else []


def owned_raw(text: str) -> str:
    """The value of `files_owned:`, minus comments and template placeholders: the rest of its line plus the list below it
    (indented lines, or bullets that start with a backtick)."""
    mo = re.search(r"\*\*files_owned:\*\*[ \t]*(.*(?:\n(?:[ \t]+\S|[-*] `).*)*)", text)
    return re.sub(r"\{[^}]*\}", "", COMMENT_RE.sub("", mo.group(1))) if mo else ""


def owned_patterns(text: str) -> tuple[list[str], list[str]]:
    """(files_owned, scope extensions) of a task, as path patterns. Paths are the backticked tokens (the prose around
    them is ignored); without backticks, the comma-separated words that look like paths."""
    raw = owned_raw(text)
    toks = re.findall(r"`([^`]+)`", raw) or [w for w in re.split(r"[,;\s]+", raw) if "/" in w or "." in w]
    owned = [norm_path(t) for t in toks if not t.startswith("{")]
    ext = get_section(split_sections(text), SCOPE_HEADING) or ""
    return [o for o in owned if o], [norm_path(m) for m in re.findall(r"^- `([^`]+)`", ext, re.M)]


def in_scope(rel: str, patterns: list[str]) -> bool:
    """The progress folder (its archive left out) and MODULE.md always are (`mh` and Docs impact rule them). The engine
    never is. The extensions change how every task is judged: only a task that names that folder may touch them."""
    if rel.startswith(f"{D}/") and not rel.startswith(f"{D}/legacy/") or rel.endswith("MODULE.md"):
        return True
    if rel.startswith((f"{H}/", f"{D}/")):
        return False
    if rel.startswith(f"{X}/"):
        patterns = [p for p in patterns if p.startswith(f"{X}/")]
    return any(rel == p or rel.startswith(p.rstrip("/") + "/") or fnmatch.fnmatch(rel, p) for p in patterns)




# ----------------------------------------------------------------------------- generated views

def _cell(s) -> str:
    return str(s if s not in (None, "") else "—").replace("|", "\\|").replace("\n", " ")


def render_progress(paths: Paths, data: dict) -> str:
    feats = data.get("features", {})
    order = roadmap_order(data)
    done, active, sched, backlog, blocked = [], [], [], [], []
    for fid in order:
        f = feats[fid]
        fst = f.get("status")
        if fst == "cancelled":
            continue
        if fst == "sketch":
            backlog.append(f"| `{fid}` | {_cell(f.get('title'))} | {_cell(f.get('goal'))} |")
            continue
        if fst == "blocked":
            blocked.append(f"| `{fid}` | {_cell(f.get('blocked_reason'))} |")
        if fst == "closing":
            active.append(f"| `{fid}` | closing | {_cell(f.get('next_role'))} | — |")
        for tid, t in f.get("tasks", {}).items():
            ref, st = f"{fid}/{tid}", t.get("status")
            if st == "done":
                done.append((t.get("closed_at") or "", ref, t.get("title"), t.get("closed_commit")))
            elif st in ("in_progress", "in_verification"):
                active.append(f"| `{ref}` | {st} | {_cell(f.get('next_role'))} | {t.get('ko_count', 0)} |")
            elif st == "todo":
                deps = ", ".join(t.get("depends_on", [])) or "—"
                sched.append(f"| {len(sched) + 1} | `{ref}` | {_cell(t.get('title'))} | {deps} |")
            elif st == "blocked":
                blocked.append(f"| `{ref}` | {_cell(t.get('blocked_reason'))} |")
    done.sort(key=lambda x: (x[0], x[1]), reverse=True)
    last5 = [f"| `{r}` | {_cell(ti)} | {_cell(d)} | {_cell(c)} |" for d, r, ti, c in done[:5]]

    def table(head: str, rows: list[str], cols: int) -> str:
        sep = "|" + "---|" * cols
        return "\n".join([head, sep] + (rows or ["|" + " — |" * cols]))

    out = [
        "# Project progress", "",
        "> GENERATED by `mh render` from `state.json`. Do not edit by hand.", "",
        "## Last 5 completed tasks", table("| Task | Title | Closed | Commit |", last5, 4), "",
        "## In progress", table("| Item | Status | Next role | KO rounds |", active, 4), "",
        "## Scheduled", table("| Order | Task | Title | Depends on |", sched, 4), "",
        "## Backlog (sketch feats)", table("| Feat | Title | Goal |", backlog, 3), "",
        "## Blocked", table("| Item | Reason |", blocked, 2),
    ]
    return "\n".join(out).rstrip("\n") + "\n"


def render_roadmap(paths: Paths, data: dict) -> str:
    feats, goals = data.get("features", {}), data.get("goals", {})

    def feat_rows(fids: list[str]) -> list[str]:
        rows = []
        for i, fid in enumerate(fids, 1):
            f = feats.get(fid)
            if not f:
                continue
            tasks = f.get("tasks", {})
            n_done = sum(1 for t in tasks.values() if t.get("status") == "done")
            rows.append(f"| {i} | `{fid}` | {_cell(f.get('title'))} | {f.get('status')} | {n_done}/{len(tasks)} |")
        return rows or ["| — | — | — | — | — |"]

    head = ["| # | Feat | Title | Status | Tasks done |", "|---|---|---|---|---|"]
    out = ["# Roadmap", "",
           "> GENERATED by `mh render` from `state.json`. Do not edit by hand.",
           "> Goal vision and long-term notes: `goals/<goal-id>.md`, next to this file.", ""]
    for gid in goal_order(data):
        g = goals[gid]
        out += [f"## {gid} — {g.get('title', '')} [{g.get('status')}]", ""] + head + feat_rows(g.get("feats", [])) + [""]
    loose = [f for f in roadmap_order(data) if not feats[f].get("goal")]
    if loose or not goals:
        out += ["## Feats without goal", ""] + head + feat_rows(loose) + [""]
    return "\n".join(out).rstrip("\n") + "\n"


# ----------------------------------------------------------------------------- state checks

def valid_hash(rep: Report, where: str, key: str, value, git: Git, allow_null: bool) -> bool:
    if value is None:
        if not allow_null:
            rep.err(f"{where}: {key} is required but null")
        return False
    if not isinstance(value, str) or not SHA_RE.match(value):
        rep.err(f"{where}: {key} is not a valid hash (>=10 hex): {value!r}")
        return False
    if git.ok and not git.commit_exists(value):
        rep.err(f"{where}: {key} {value} does not exist in git (shallow clone? use fetch-depth 0)")
        return False
    return True


def load_state(paths: Paths, rep: Report) -> dict | None:
    if not paths.state.exists():
        rep.err(f"{paths.rel(paths.state)} does not exist")
        return None
    try:
        data = load_state_raw(paths)
    except json.JSONDecodeError as exc:
        rep.err(f"{paths.rel(paths.state)} is not valid JSON: {exc}")
        return None
    if not isinstance(data, dict) or data.get("schema_version") != FORMAT:
        rep.err(f"state.json: unsupported schema_version (expected {FORMAT}, as in FORMAT)")
        return None
    if not isinstance(data.get("features"), dict) or not isinstance(data.get("goals", {}), dict):
        rep.err("state.json: 'features' and 'goals' must be objects")
        return None
    data.setdefault("goals", {})
    return data


def validate_schema(paths: Paths, data: dict, rep: Report) -> bool:
    sp = paths.h / "schemas" / "state.schema.json"
    if not sp.exists():
        return True
    try:
        import jsonschema  # type: ignore
    except ImportError:
        return True  # optional: `uv run --with jsonschema` enables it (CI does)
    validator = jsonschema.Draft7Validator(json.loads(read(sp)))
    clean = True
    for e in sorted(validator.iter_errors(data), key=lambda e: [str(x) for x in e.absolute_path]):
        loc = "/".join(str(x) for x in e.absolute_path) or "<root>"
        rep.err(f"state.json schema [{loc}]: {e.message}")
        clean = False
    return clean


def has_cycle(deps: dict[str, list[str]]) -> bool:
    state: dict[str, int] = {}

    def visit(n: str) -> bool:
        if state.get(n) == 1:
            return True
        if state.get(n) == 2:
            return False
        state[n] = 1
        for d in deps.get(n, []):
            if d in deps and visit(d):
                return True
        state[n] = 2
        return False

    return any(visit(n) for n in deps)


def overlaps(a: str, b: str) -> bool:
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def check_goals(paths: Paths, data: dict, rep: Report) -> None:
    for gid, g in data["goals"].items():
        if not ANY_GOAL_RE.match(gid) or len(gid) > ID_MAX:
            rep.err(f"{gid}: goal id must be 'goal-' and then letters, digits, '_', '-' or '.' (at most {ID_MAX} characters)")
        if not isinstance(g, dict):
            rep.err(f"{gid}: entry must be an object")
            continue
        if g.get("status") not in GOAL_STATUS:
            rep.err(f"{gid}: invalid goal status {g.get('status')!r}")
        for fid in g.get("feats", []):
            f = data["features"].get(fid)
            if f is None:
                rep.err(f"{gid}: lists a feat that does not exist: {fid}")
            elif f.get("goal") != gid:
                rep.err(f"{gid}: lists {fid} but that feat has goal={f.get('goal')!r}")
        gp = paths.goals / f"{gid}.md"
        if not gp.exists():
            rep.err(f"{paths.rel(gp)} does not exist")
        elif not read(gp).lstrip().startswith(f"# {gid}"):
            rep.err(f"{paths.rel(gp)}: title must start with '# {gid}'")
        if g.get("status") == "done":
            open_f = [f for f in g.get("feats", []) if data["features"].get(f, {}).get("status") not in ("done", "cancelled")]
            if open_f:
                rep.err(f"{gid}: goal 'done' with open feats: {', '.join(open_f)}")


def check_state(paths: Paths, data: dict, rep: Report, git: Git, limit: int) -> None:
    for fid, f in data["features"].items():          # one number on two branches is fine: the id tells them apart
        if not ANY_FEAT_RE.match(fid) or len(fid) > ID_MAX:
            rep.err(f"{fid}: feat id must be 'feat-' and then letters, digits, '_', '-' or '.' (at most {ID_MAX} characters)")
        if not isinstance(f, dict):
            rep.err(f"{fid}: entry must be an object")
            continue
        st, nr = f.get("status"), f.get("next_role")
        if st not in FEAT_STATUS:
            rep.err(f"{fid}: invalid feat status {st!r}")
            continue
        if nr not in ROLES:
            rep.err(f"{fid}: invalid next_role {nr!r}")
        branch = f.get("branch")
        if isinstance(branch, str) and "named" not in f and not fid.startswith(f"feat-{branch.replace('/', '-')}-"):
            rep.err(f"{fid}: id does not match branch '{branch}' (expected prefix 'feat-{branch.replace('/', '-')}-')")
        gid = f.get("goal")
        if gid is not None:
            g = data["goals"].get(gid)
            if g is None:
                rep.err(f"{fid}: goal {gid} does not exist")
            elif fid not in g.get("feats", []):
                rep.err(f"{fid}: goal {gid} does not list this feat in its 'feats'")

        tasks = f.get("tasks")
        if not isinstance(tasks, dict):
            rep.err(f"{fid}: 'tasks' must be an object")
            continue
        if st == "sketch":
            if tasks:
                rep.err(f"{fid}: a 'sketch' feat has no tasks (promote it to 'planned' first)")
            if nr not in ("planner", "none"):
                rep.err(f"{fid}: a 'sketch' feat can only hand off to planner/none (next_role={nr})")
            for k in ("planned_commit", "closed_commit"):
                if f.get(k) is not None:
                    rep.err(f"{fid}: a 'sketch' feat cannot have {k}")
            check_feature_files(paths, fid, f, tasks, rep, git)
            continue
        if not tasks and st != "cancelled":
            rep.err(f"{fid}: feat has no tasks")

        # feat hashes (hash paradox: planned_commit may only be null while 'planned')
        if st in ("in_progress", "closing", "done"):
            valid_hash(rep, fid, "planned_commit", f.get("planned_commit"), git, allow_null=False)
        elif f.get("planned_commit") is not None:
            valid_hash(rep, fid, "planned_commit", f.get("planned_commit"), git, allow_null=True)
        if st in ("closing", "done"):
            ok = valid_hash(rep, fid, "closed_commit", f.get("closed_commit"), git, allow_null=False)
            pending = [t for t, v in tasks.items() if isinstance(v, dict) and v.get("status") not in ("done", "cancelled")]
            if pending:
                rep.err(f"{fid}: feat '{st}' with open tasks: {', '.join(pending)}")
            if st == "closing" and nr != "maintainer":
                rep.err(f"{fid}: feat 'closing' must hand off to maintainer (next_role={nr})")
            if st == "done" and nr not in ("planner", "user", "none"):
                rep.err(f"{fid}: feat 'done' cannot have next_role={nr}")
            pc, cc = f.get("planned_commit"), f.get("closed_commit")
            if ok and git.ok and isinstance(pc, str) and pc != cc and not git.is_ancestor(pc, cc):
                rep.err(f"{fid}: planned_commit is not an ancestor of closed_commit")
        elif f.get("closed_commit") is not None:
            rep.err(f"{fid}: closed_commit set on a feat that is not 'closing'/'done'")
        if st == "planned":
            started = [t for t, v in tasks.items() if isinstance(v, dict) and v.get("status") in STARTED]
            if started:
                rep.err(f"{fid}: feat 'planned' with started tasks: {', '.join(started)}")
        if st == "in_progress" and tasks and all(isinstance(v, dict) and v.get("status") in ("done", "cancelled") for v in tasks.values()) and nr != "verifier":
            if nr in ("planner", "user"):
                rep.warn(f"{fid}: all tasks closed, waiting for the {nr} (feat pass KO or escalation): a corrective task, or hand back to the verifier")
            else:
                rep.warn(f"{fid}: all tasks closed but feat is in_progress with next_role={nr}: the verifier's feat pass is missing")
        if st not in ("done", "cancelled") and nr not in ("none", None) and not str(f.get("handoff_note", "")).strip():
            rep.warn(f"{fid}: empty handoff_note")
        if st == "blocked" and not f.get("blocked_reason"):
            rep.warn(f"{fid}: 'blocked' feat without blocked_reason")
        for rel in f.get("relates_to", []) or []:
            if rel not in data["features"]:
                rep.err(f"{fid}: relates_to points to a missing feat: {rel}")

        deps_graph: dict[str, list[str]] = {}
        for tid, t in tasks.items():
            where = f"{fid}/{tid}"
            if not TASK_ID_RE.match(tid):
                rep.err(f"{where}: invalid task id (expected Tnn)")
            if not isinstance(t, dict):
                rep.err(f"{where}: entry must be an object")
                continue
            ts = t.get("status")
            if ts not in TASK_STATUS:
                rep.err(f"{where}: invalid task status {ts!r}")
                continue
            ko = t.get("ko_count")
            if not isinstance(ko, int) or isinstance(ko, bool) or ko < 0:
                rep.err(f"{where}: ko_count must be an integer >= 0")
                ko = 0
            if "kind" in t and t["kind"] not in KINDS:
                rep.err(f"{where}: kind must be one of {', '.join(KINDS)} (set by `mh task new --kind` / `mh task kind`)")
            if "ko_fix" in t and t["ko_fix"] not in TIERS:
                rep.err(f"{where}: ko_fix must be one of {', '.join(TIERS)} (set by `mh task ko --fix`)")
            if "tier" in t and t["tier"] not in TIERS:
                rep.err(f"{where}: tier must be one of {', '.join(TIERS)} (set by `mh task new --tier` / `mh task tier`)")
            deps = t.get("depends_on", [])
            if not isinstance(deps, list):
                rep.err(f"{where}: depends_on must be a list")
                deps = []
            deps_graph[tid] = [d for d in deps if isinstance(d, str)]
            for d in deps_graph[tid]:
                if d == tid:
                    rep.err(f"{where}: depends on itself")
                elif d not in tasks:
                    rep.err(f"{where}: depends_on references a missing task: {d}")
                elif ts in STARTED and isinstance(tasks[d], dict) and tasks[d].get("status") != "done":
                    rep.err(f"{where}: is '{ts}' but its dependency {d} is not 'done'")

            if ts in STARTED:
                valid_hash(rep, where, "planned_commit", t.get("planned_commit"), git, allow_null=False)
            elif t.get("planned_commit") is not None:
                valid_hash(rep, where, "planned_commit", t.get("planned_commit"), git, allow_null=True)
            if ts == "done":
                ok = valid_hash(rep, where, "closed_commit", t.get("closed_commit"), git, allow_null=False)
                pc, cc = t.get("planned_commit"), t.get("closed_commit")
                if ok and git.ok:
                    if not git.is_ancestor(cc, "HEAD"):
                        rep.err(f"{where}: closed_commit is not an ancestor of HEAD")
                    if isinstance(pc, str) and (pc == cc or not git.is_ancestor(pc, cc)):
                        rep.err(f"{where}: planned_commit must be a strict ancestor of closed_commit")
            elif t.get("closed_commit") is not None:
                rep.err(f"{where}: closed_commit set on a task that is not 'done'")

            # loop breaker (ko_count)
            if ko >= limit:
                if ts == "done":
                    rep.err(f"{where}: sealed with ko_count={ko} >= {limit}: the planner must reset ko_count when replanning after escalation")
                elif ts in ("in_progress", "in_verification") and nr not in ("planner", "user"):
                    rep.err(f"{where}: ko_count={ko} >= {limit} (loop breaker) but next_role={nr}: escalate to planner/user")
            if ts == "blocked" and not t.get("blocked_reason"):
                rep.warn(f"{where}: 'blocked' task without blocked_reason")

        if has_cycle(deps_graph):
            rep.err(f"{fid}: cyclic task dependencies")

        groups: dict[str, list[str]] = {}
        for tid, t in tasks.items():
            if isinstance(t, dict) and t.get("parallel_group"):
                groups.setdefault(str(t["parallel_group"]), []).append(tid)
        for gname, members in groups.items():
            owned: dict[str, list[str]] = {}
            for a in members:
                for b in members:
                    if a != b and b in tasks[a].get("depends_on", []):
                        rep.err(f"{fid}: {a} and {b} share parallel group '{gname}' but {a} depends on {b}")
                tf = find_task_file(paths, fid, a)
                items: list[str] = []
                if tf:
                    items = split_items(re.sub(r"\n\s*(?:[-*] )?", ", ", owned_raw(read(tf))))
                if not items:
                    rep.err(f"{fid}/{a}: in parallel group '{gname}' but declares no files_owned")
                owned[a] = items
            for a in members:
                for b in members:
                    if a < b and any(overlaps(x, y) for x in owned.get(a, []) for y in owned.get(b, [])):
                        rep.err(f"{fid}: {a} and {b} (group '{gname}') overlap in files_owned")

        check_feature_files(paths, fid, f, tasks, rep, git)


def check_feature_files(paths: Paths, fid: str, f: dict, tasks: dict, rep: Report, git: Git) -> None:
    fdir = paths.feat_dir(fid)
    st = f.get("status")
    if st == "cancelled" and not fdir.exists():
        return
    feat_md, prog_md = fdir / "FEAT.md", fdir / "PROGRESS.md"
    required = (feat_md,) if st == "sketch" else (feat_md, prog_md)
    for p in required:
        if not p.exists():
            rep.err(f"{paths.rel(p)} does not exist")
    if feat_md.exists():
        text = read(feat_md)
        if not text.lstrip().startswith(f"# {fid}"):
            rep.err(f"{paths.rel(feat_md)}: title must start with '# {fid}'")
        secs = split_sections(text)
        for h in (SKETCH_HEADINGS if st == "sketch" else FEAT_HEADINGS):
            if get_section(secs, h) is None:
                rep.err(f"{paths.rel(feat_md)}: missing section '## {h}'")
    if st == "sketch":
        return

    points: dict[str, list[tuple[bool, str]]] = {}
    if prog_md.exists():
        for line in read(prog_md).splitlines():
            m = POINT_RE.match(line)
            if m:
                points.setdefault(m.group(2), []).append((m.group(1).lower() == "x", line))

    for tid, t in tasks.items():
        if not isinstance(t, dict):
            continue
        ts, where = t.get("status"), f"{fid}/{tid}"
        tf = find_task_file(paths, fid, tid)
        if ts != "cancelled" and tf is None:
            rep.err(f"{where}: missing {paths.rel(fdir)}/tasks/{tid}-*.md")
        pts = points.get(tid, [])
        if ts != "cancelled" and not pts:
            rep.err(f"{where}: PROGRESS.md has no TODO points '- [ ] {tid}.n ...' (each task needs at least one)")
        if ts in ("in_verification", "done") and any(not d for d, _ in pts):
            rep.err(f"{where}: is '{ts}' but has unchecked TODO points in PROGRESS.md")
        if ts == "done":
            for _, line in pts:
                m = POINT_COMMIT_RE.search(line)
                if not m:
                    rep.err(f"{where}: closed point without commit hash (run `mh point sync {fid}`): {line.strip()[:70]}")
                elif git.ok and not git.commit_exists(m.group(1)):
                    rep.err(f"{where}: commit {m.group(1)} of a point does not exist in git")
        if ts == "todo" and any(d for d, _ in pts):
            rep.warn(f"{where}: is 'todo' but has checked points")
        if tf is not None and ts != "cancelled":
            check_task_file(paths, fid, tid, t, tf, rep)


def check_task_file(paths: Paths, fid: str, tid: str, t: dict, tf: Path, rep: Report) -> None:
    rel = paths.rel(tf)
    text = read(tf)
    if not text.lstrip().startswith(f"# {fid}/{tid}"):
        rep.err(f"{rel}: title must start with '# {fid}/{tid}'")
    secs = split_sections(text)
    for h in TASK_HEADINGS:
        if get_section(secs, h) is None:
            rep.err(f"{rel}: missing section '## {h}'")
    if TDD_MARK not in text:
        rep.err(f"{rel}: missing the '{TDD_MARK}' declaration (always, in every task)")
    status = t.get("status")

    tests = get_section(secs, "Required unit tests")
    if tests is not None and not any(r and r[0].isdigit() for r in table_rows(tests)):
        rep.err(f"{rel}: 'Required unit tests' has no test (numbered row)")

    flow = get_section(secs, "Flow tests")
    if flow is not None and not flow.strip().lower().startswith("not applicable"):
        if not re.search(r"Confirmed by user:\*{0,2}\s*yes\b(?!\s*\|)", flow, re.I):
            rep.err(f"{rel}: has flow tests but no 'Confirmed by user: yes' (the planner must ask)")

    if t.get("asked") and status not in ("done", "blocked") and t["asked"] != asked_hash(text):
        rep.warn(f"{rel}: what it asks changed after it was planned. The planner records why: `mh plan record {fid} --note \"<why>\"`")

    q = get_section(secs, "Open questions")
    if q is not None and status != "blocked":
        pend = unresolved_questions(q)
        if pend:
            rep.err(f"{rel}: {len(pend)} unresolved 'Open questions' on a '{status}' task. Resolve them (prefix ✅) or block the task")

    idx = text.find("## Verifier feedback")
    fb_full = (text[idx:] if idx >= 0 else "") + "\n" + (read(rounds_file(tf)) if rounds_file(tf).exists() else "")
    ko_rounds = len(re.findall(r"###\s*Round\s+\d+\s*[—-]\s*KO", fb_full))
    if status == "done" and not re.search(r"###\s*Round\s+\d+\s*[—-]\s*OK", fb_full):
        rep.err(f"{rel}: 'done' task without a verifier '### Round N — OK'")
    if isinstance(t.get("ko_count"), int) and ko_rounds < t["ko_count"]:
        rep.err(f"{rel}: ko_count={t['ko_count']} but only {ko_rounds} KO rounds are documented")


# ----------------------------------------------------------------------------- modules

def code_dirs(paths: Paths, cfg: dict) -> tuple[list[str], list[str]]:
    """(dirs with code files, dirs with a MODULE.md) below code_roots, honoring excludes/ignores."""
    with_code, with_md = [], []
    for cr in cfg["code_roots"]:
        base = paths.root / cr
        if not base.is_dir() or is_ignored(cr, cfg["ignore"]):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            rel_dir = Path(dirpath).relative_to(paths.root).as_posix()
            up = "" if rel_dir == "." else rel_dir + "/"
            dirnames[:] = sorted(d for d in dirnames       # hidden folders (the harness, .github, tool caches) hold no modules
                                 if not d.startswith(".") and d not in cfg["exclude_dirs"]
                                 and up + d not in cfg["exclude_dirs"] and not is_ignored(up + d, cfg["ignore"]))
            if any(Path(fn).suffix in cfg["code_ext"] for fn in filenames):
                with_code.append(rel_dir)
            if "MODULE.md" in filenames:
                with_md.append(rel_dir)
    return with_code, with_md


def module_debt(paths: Paths) -> list[str] | None:
    """Folders whose MODULE.md was missing or filler when the project took the rule on; None = never written down."""
    try:
        return load_state_raw(paths).get("module_debt")
    except (OSError, ValueError, AttributeError):
        return None


def modules_missing(paths: Paths, cfg: dict) -> list[str]:
    with_code, with_md = code_dirs(paths, cfg)
    known = {*with_md, *(module_debt(paths) or [])}
    return [d for d in with_code if d not in known]


TEMPLATE_HINT_RE = re.compile(r"\{[^}]+\}|^\| `calculateTax` ")
FILLER = {"", "tbd", "tba", "todo", "wip", "fixme", "pending", "to be defined", "to be documented", "pendiente", "por definir",
          "por documentar", "…"}


def module_problems(paths: Paths, rel: str) -> list[str]:
    """Why the MODULE.md of a folder says nothing: a section is missing or empty, or still has the text of the template."""
    text = read(paths.root / rel / "MODULE.md")
    hints = {l.strip() for l in read(paths.templates / "MODULE.md").splitlines() if TEMPLATE_HINT_RE.search(l) and not l.startswith((">", "#"))}
    left = [l.strip() for l in text.splitlines() if l.strip() in hints]
    out = [f"still has template text: {left[0][:80]}"] if left else []
    secs = split_sections(text)
    for h in MODULE_HEADINGS:
        body = get_section(secs, h)
        said = " ".join(l for l in (body or "").splitlines() if not l.startswith(">") and l.strip() not in hints).strip(" \t-*_.:").lower()
        if body is None:
            out.append(f"missing section '## {h}'")
        elif not left and (said in FILLER or h == "Purpose" and said in ("—", "none", "n/a")):
            out.append(f"section '{h}' says nothing")
    return out


def owes_module(paths: Paths, cfg: dict, rel: str) -> bool:
    d = paths.root / rel
    return d.is_dir() and any(p.suffix in cfg["code_ext"] for p in d.iterdir()) and (
        not (d / "MODULE.md").exists() or bool(module_problems(paths, rel)))


def take_module_debt(paths: Paths, cfg: dict, data: dict) -> list[str]:
    """Write down the folders that owe their MODULE.md today. Whoever calls it makes sure that it happens once."""
    data["module_debt"] = [d for d in code_dirs(paths, cfg)[0] if owes_module(paths, cfg, d)]
    return data["module_debt"]


def modules_orphans(paths: Paths, cfg: dict) -> list[str]:
    with_code, with_md = code_dirs(paths, cfg)
    return [d for d in with_md if not any(c == d or c.startswith(d + "/") for c in with_code)]


def mapped_modules(paths: Paths) -> dict[str, Path]:
    mapped: dict[str, Path] = {}
    if paths.project_map.exists():
        for cells in table_rows(read(paths.project_map)):
            if not cells or not cells[0]:
                continue
            c0 = cells[0]
            if c0.lower() == "path" or c0.startswith("_(") or not c0.startswith("`"):
                continue
            path = norm_path(c0)
            mapped[path] = paths.root / path
    return mapped


def check_modules(paths: Paths, cfg: dict, rep: Report) -> None:
    mapped = mapped_modules(paths)
    debt = set(module_debt(paths) or [])
    free = lambda d: d in debt or is_ignored(d, cfg["ignore"])  # noqa: E731
    for path, d in mapped.items():
        if not d.is_dir():
            rep.err(f"PROJECT_MAP.md: '{path}' is not a folder (removed or moved? update the map and its MODULE.md)")
        elif not (d / "MODULE.md").exists() and not free(path):
            rep.err(f"PROJECT_MAP.md: '{path}' has no MODULE.md")

    for cr in cfg["code_roots"]:
        if not (paths.root / cr).is_dir():
            rep.warn(f"config.toml: code root '{cr}' does not exist")
    for key, what, why in relaxations(paths):
        if not why:
            rep.warn(f"config.toml: modules.{key} leaves out '{what}' without saying why: write \"{what} # <reason>\"")
    with_code, with_md = code_dirs(paths, cfg)
    if debt:
        rep.note = f" · {len(debt)} folders owe their MODULE.md (`mh modules relaxed`)"
    moved = " (it comes from a folder that owed it: `mh modules move <old> <new>`)" if any(not (paths.root / d).exists() for d in debt) else ""
    for d in with_code:
        if d not in with_md:
            if d not in debt:
                rep.err(f"{d}: code folder without MODULE.md{moved}")
        elif d not in mapped:
            rep.warn(f"{d}: has MODULE.md but is not listed in PROJECT_MAP.md")
    for d in modules_orphans(paths, cfg):
        rep.err(f"{d}/MODULE.md: orphan (no code left in the folder): delete or move it and update PROJECT_MAP.md")

    for path in dict.fromkeys([*mapped, *with_md]):
        if (paths.root / path / "MODULE.md").exists() and not free(path):
            for p in module_problems(paths, path):
                rep.err(f"{path}/MODULE.md: {p}")


# ----------------------------------------------------------------------------- engine, required files, views

EXT_NAMES = {"config.toml", "PROJECT.md", "README.md", "user-rules", "checks", "skills"}   # what this engine reads in X


def root_agents(paths: Paths) -> str:
    """What AGENTS.md at the repo root must hold."""
    return read(paths.agents_src)


def ignored_engine_files(git: Git) -> set[str]:
    r = git.run("ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--", H) if git.ok else None
    return {f.removeprefix(H + "/") for f in r.stdout.split("\0") if f} if r else set()


def check_files(paths: Paths, rep: Report) -> None:
    for p in (paths.config, paths.project, paths.project_map, paths.state, paths.progress, paths.roadmap):
        if not p.exists():
            rep.err(f"missing mandatory harness file: {paths.rel(p)} (`mh init` creates what is missing)")
    for p in sorted(paths.ext.iterdir()) if paths.ext.is_dir() else []:
        if p.name not in EXT_NAMES and not p.name.startswith("."):
            near = difflib.get_close_matches(p.name, EXT_NAMES, 1)
            rep.err(f"{paths.rel(p)}: mharness v{harness_version(paths)} reads nothing with that name"
                    + (f", did you mean {near[0]}?" if near else "") + " (protocols/extensions.md)")
    readme = paths.root / "README.md"
    if not readme.exists():
        rep.err("README.md does not exist (must mention: 'Developed with the support of mharness')")
    elif not README_RE.search(read(readme)):
        rep.err("README.md must contain the line 'Developed with the support of [mharness](...)'")
    if not paths.installed():
        return
    agents = paths.root / "AGENTS.md"
    if not agents.exists() or read(agents) != root_agents(paths):
        rep.err("AGENTS.md at the repo root is missing or edited by hand: run `mh sync` (your own rules: `mh rule add`)")
    if (paths.root / "BOOTSTRAP.md").exists():
        rep.warn("BOOTSTRAP.md is only for new installs and mharness is already installed here: delete it")


def check_views(paths: Paths, data: dict, rep: Report) -> None:
    for p, fn in ((paths.progress, render_progress), (paths.roadmap, render_roadmap)):
        if p.exists() and read(p) != fn(paths, data):
            rep.err(f"{paths.rel(p)} is stale or hand-edited: run `mh render`")


# ----------------------------------------------------------------------------- base immutability

def blobs(git: Git, ref: str, folder: str) -> dict[str, str]:
    """{path below folder: content hash} of every file of `folder` at `ref`."""
    r = git.run("ls-tree", "-r", "-z", "--full-tree", ref, "--", git.prefix() + folder + "/")
    rows = [x.partition("\t") for x in r.stdout.split("\0") if x] if r.returncode == 0 else []
    return {path.removeprefix(git.prefix() + folder + "/"): meta.split()[2] for meta, _, path in rows}


def check_base_immutability(paths: Paths, data: dict, base: str, git: Git, rep: Report) -> None:
    """Sealed work is the same as at the base, by content: it may have moved (v0.6 took the data out of the engine)."""
    if not git.ok:
        rep.warn("--base needs a git repository: immutability check skipped")
        return
    state, feats = paths.rel(paths.state), paths.rel(paths.features)
    old, was = state_at_ref(paths, git, base), feats
    if old is None:
        old_raw, was = git.show(base, OLD_STATE), f"{H}/features"
        if old_raw is None:
            rep.warn(f"--base {base}: no {state} at that ref (first feat?)")
            return
        try:
            old = json.loads(old_raw)
        except json.JSONDecodeError:
            rep.warn(f"--base {base}: state.json at the base is not valid JSON")
            return
    if "module_debt" in old and len(data.get("module_debt") or []) > len(old["module_debt"]):
        rep.err(f"state.json: module_debt is longer than at {base}: folders that owe their MODULE.md can only leave that list")
    before, after = blobs(git, base, was), blobs(git, "HEAD", feats)
    keys = ("title", "status", "planned_commit", "closed_commit", "depends_on")
    for fid, of in (old.get("features") or {}).items():
        nf = data["features"].get(fid)
        if of.get("status") == "done":
            if not nf or nf.get("status") != "done" or nf.get("closed_commit") != of.get("closed_commit"):
                rep.err(f"{fid}: feat was sealed (done) at {base} and changed or disappeared")
        for tid, ot in (of.get("tasks") or {}).items():
            if ot.get("status") != "done":
                continue
            nt = (nf or {}).get("tasks", {}).get(tid)
            if not nt or any(nt.get(k) != ot.get(k) for k in keys):
                rep.err(f"{fid}/{tid}: task was sealed (done) at {base} and changed or disappeared: sealed tasks are immutable")
            mine = re.compile(rf"{re.escape(fid)}/tasks/{tid}[-.]")
            changed = sorted(f for f in before.keys() | after.keys() if mine.match(f) and before.get(f) != after.get(f))
            if changed:
                rep.err(f"{fid}/{tid}: files of a sealed task modified since {base}: {', '.join(changed)}")
    legacy = paths.rel(paths.legacy)
    then, now = blobs(git, base, legacy), blobs(git, "HEAD", legacy)
    edited = sorted(f for f in then.keys() & now.keys() if f != "INDEX.md" and then[f] != now[f])
    if edited:
        rep.err(f"{legacy}/ is read-only, modified since {base}: {', '.join(edited)}")


# ----------------------------------------------------------------------------- project checks (checks/ of the extensions)

def check_registry(paths: Paths, rep: Report) -> list[tuple[Path, str]]:
    """Validate the folder of project checks: every script registered in its README.md and vice versa.

    Returns the runnable (script, speed) pairs in name order. Sub-folders (helpers) are not checks.
    """
    d = paths.checks
    if not d.is_dir():
        return []
    rows: dict[str, str] = {}
    if paths.checks_registry.exists():
        for line in read(paths.checks_registry).splitlines():
            m = CHECK_ROW_RE.match(line.strip())
            if m:
                rows[m.group(1)] = m.group(2).lower()
    files = sorted(p.name for p in d.iterdir() if p.is_file() and p.name not in ("README.md", ".gitkeep"))
    out = []
    for name in files:
        rel = f"{paths.rel(d)}/{name}"
        if not CHECK_NAME_RE.match(name):
            rep.err(f"{rel}: project check names are `NN-name.py` or `NN-name.sh` (lowercase, NN = run order)")
        elif name not in rows:
            rep.err(f"{rel}: not registered in {paths.rel(paths.checks_registry)} (only the planner adds checks)")
        elif rows[name] not in CHECK_SPEEDS:
            rep.err(f"{paths.rel(paths.checks_registry)}: `{name}` speed must be fast or slow, not '{rows[name]}'")
        else:
            out.append((d / name, rows[name]))
    for name in rows:
        if name not in files:
            rep.err(f"{paths.rel(paths.checks_registry)}: `{name}` is registered but {paths.rel(d)}/{name} does not exist")
    return out


def check_command(p: Path) -> list[str] | None:
    if p.suffix == ".py":
        uv = shutil.which("uv")
        return [uv, "run", "--quiet", "--script", str(p)] if uv else [sys.executable, str(p)]
    sh = shutil.which("sh")
    return [sh, str(p)] if sh else None


def run_project_checks(paths: Paths, cfg: dict, git: Git, entries: list[tuple[Path, str]], scope: str,
                       base: str | None, rep: Report) -> None:
    """Run the registered checks: `fast` ones only (pre-commit default) or `all` of them (mh check, CI).

    Contract for a check: cwd = repo root; exit 0 = OK, anything else = violation (its output is reported).
    Environment: MHARNESS_CHECKS (fast|all), MHARNESS_ROOT, MHARNESS_BASE (if any), MHARNESS_STAGED (staged files,
    one per line: lets a lint look only at what is being committed).
    """
    todo = [(p, s) for p, s in entries if scope == "all" or s == "fast"]
    if not todo:
        return
    staged = git.run("diff", "--cached", "--name-only").stdout if git.ok else ""
    env = dict(os.environ, MHARNESS_CHECKS=scope, MHARNESS_ROOT=str(paths.root), MHARNESS_BASE=base or "",
               MHARNESS_STAGED=staged)
    for p, speed in todo:
        rel = paths.rel(p)
        cmd = check_command(p)
        if cmd is None:
            rep.err(f"{rel}: needs `sh` on PATH (on Windows prefer .py checks)")
            continue
        try:
            r = subprocess.run(cmd, cwd=paths.root, env=env, capture_output=True, text=True,
                               timeout=cfg["check_timeout"])
        except subprocess.TimeoutExpired:
            rep.err(f"{rel} ({speed}): timed out after {cfg['check_timeout']}s ([checks] timeout_seconds)")
            continue
        if r.returncode != 0:
            tail = (r.stdout + r.stderr).strip().splitlines()[-CHECK_OUTPUT_LINES:]
            rep.err(f"{rel} ({speed}): failed (exit {r.returncode})" + "".join(f"\n    {l}" for l in tail))


# ----------------------------------------------------------------------------- skills

def frontmatter(text: str) -> dict[str, str] | None:
    """`key: value` YAML frontmatter between the first two `---` lines; None when there is none. A value is always one
    line: block (`>`, `|`) and continued values are folded, lists joined with commas, nested maps read as empty."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    out: dict[str, str] = {}
    end = next((i for i, l in enumerate(lines[1:], 1) if l.strip() == "---"), None)
    if end is None:
        return None
    i = 1
    while i < end:
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", lines[i])
        i += 1
        if not m:
            continue
        val, more = m.group(2).strip(), []
        while i < end and (not lines[i].strip() or lines[i][0] in " \t" or lines[i].startswith("- ")):
            more.append(lines[i].strip())
            i += 1
        more = [l for l in more if l]
        if re.fullmatch(r"[>|][+-]?\d?", val):
            val = " ".join(more)
        elif more and all(l.startswith("- ") for l in more) and not val:
            val = ", ".join(l[2:].strip() for l in more)
        elif val:
            val = " ".join([val] + more)
        out[m.group(1)] = val.strip('"').strip("'")
    return out


def skill_roles(value: str) -> list[str]:
    return [r for r in re.split(r"[\s,\[\]]+", value) if r]


def sketch_skills(paths: Paths) -> set[str]:
    """Skills proposed and not yet verified, as `mh` recorded them: the word that counts when a file says otherwise."""
    try:
        return set(load_state_raw(paths).get("sketch_skills") or [])
    except (OSError, ValueError, AttributeError):       # no state yet, or a broken one: check_state says so
        return set()


def load_skills(paths: Paths, rep: Report | None = None, folder: Path | None = None) -> dict[str, dict]:
    """Every <name>/SKILL.md of the project's skills (or of `folder`) by name: {name, description, events, task, task_roles,
    source, path, sketch}. A skill without `status` is ready.

    Problems go to `rep` (the guardian); `mh` calls it without one and gets what is valid.
    """
    out: dict[str, dict] = {}
    folder = folder or paths.skills
    if not folder.is_dir():
        return out
    bad = (lambda m: rep.err(m)) if rep else (lambda m: None)
    sketches = sketch_skills(paths) if folder == paths.skills else set()
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        f = d / "SKILL.md"
        rel = paths.rel(f)
        if not f.exists():
            bad(f"{paths.rel(d)}/: a skill folder needs a SKILL.md (`mh skill add`)")
            continue
        fm = frontmatter(read(f))
        if fm is None:
            bad(f"{rel}: missing frontmatter (--- name / description / when ---)")
            continue
        missing = [k for k in SKILL_KEYS if not fm.get(k)]
        if missing:
            bad(f"{rel}: frontmatter needs {', '.join(missing)}")
            continue
        if fm["name"] != d.name or not SKILL_NAME_RE.match(d.name):
            bad(f"{rel}: name '{fm['name']}' must equal its folder name (lowercase, digits, '-')")
        when = skill_roles(fm["when"])
        wrong = [w for w in when if w != "task" and w not in SKILL_EVENTS]
        if wrong:
            bad(f"{rel}: unknown when {', '.join(wrong)} (use: task, {', '.join(SKILL_EVENTS)})")
        task_roles = skill_roles(fm.get("roles") or ", ".join(TASK_SKILL_ROLES)) if "task" in when else []
        if [r for r in task_roles if r not in TASK_SKILL_ROLES]:
            bad(f"{rel}: roles of a task skill are implementer and/or verifier, not '{fm.get('roles')}'")
        src = fm.get("source")
        if src and not (paths.root / src).exists():
            bad(f"{rel}: source {src} does not exist (the skill it points to was moved or deleted)")
        sketch = fm.get("status", "").lower() == "sketch"
        if d.name in sketches and not sketch:
            bad(f"{rel}: its status was changed by hand. Put `status: sketch` back: `mh` makes it ready when a task that develops "
                "it is sealed (protocols/skills.md)")
        out[fm["name"]] = {"name": fm["name"], "description": fm["description"], "events": [w for w in when if w in SKILL_EVENTS],
                           "task": "task" in when, "task_roles": task_roles, "source": src, "path": rel,
                           "sketch": sketch or d.name in sketches}
    return out


def event_skills(skills: dict[str, dict], role: str) -> list[tuple[dict, list[str]]]:
    """(skill, its events) for the events this role runs."""
    out = []
    for s in skills.values():
        ev = [e for e in s["events"] if SKILL_EVENTS[e] == role]
        if ev and not s["sketch"]:
            out.append((s, ev))
    return out


def check_task_skills(paths: Paths, data: dict, skills: dict[str, dict], rep: Report) -> None:
    """Skills the planner assigned to open tasks exist, are ready task skills, and go to roles they allow."""
    for fid, f in data["features"].items():
        for tid, t in (f.get("tasks") or {}).items():
            if not isinstance(t, dict) or t.get("status") in ("done", "cancelled"):
                continue
            for name, roles in (t.get("skills") or {}).items():
                s = skills.get(name)
                if not s:
                    rep.err(f"{fid}/{tid}: skill '{name}' does not exist in {paths.rel(paths.skills)}/")
                elif s["sketch"]:
                    rep.err(f"{fid}/{tid}: skill '{name}' is a sketch: no task can use it until it is ready")
                elif not s["task"]:
                    rep.err(f"{fid}/{tid}: skill '{name}' is not a task skill (its when has no 'task')")
                elif [r for r in roles if r not in s["task_roles"]]:
                    rep.err(f"{fid}/{tid}: skill '{name}' is for {', '.join(s['task_roles'])}, not {', '.join(roles)}")


# ----------------------------------------------------------------------------- main

def check_growth(paths: Paths, cfg: dict, rep: Report) -> None:
    """Warnings (never errors) for the files every agent reads at startup: they must stay small."""
    for role in ("all",) + PROMPT_ROLES:
        rules = user_rules(paths, role)
        rel = paths.rel(paths.rules_file(role))
        if len(rules) > cfg["rules_max"]:
            rep.warn(f"{rel}: {len(rules)} rules (limit {cfg['rules_max']}): merge or drop some (`mh rule edit|rm`)")
        for n, _, text in rules:
            if len(text) > cfg["rule_chars"]:
                rep.warn(f"{rel}: UR-{n:02d} has {len(text)} chars (limit {cfg['rule_chars']}): shorten it (`mh rule edit`)")
    _, with_md = code_dirs(paths, cfg)
    for d in with_md:
        f = paths.root / d / "MODULE.md"
        size, limit = f.stat().st_size, cfg["module_kb"] * 1024        # bytes, as `mh task submit` measures it
        if size > limit:
            rep.warn(f"{d}/MODULE.md: {size / 1024:.1f} KB (limit {cfg['module_kb']}): keep what the code is now, drop "
                     f"history, or split the folder (protocols/module-docs.md)")
        elif size >= limit * MODULE_NEAR:
            rep.warn(f"{d}/MODULE.md: {size / 1024:.1f} KB, {size * 100 // limit}% of its limit ({cfg['module_kb']} KB): "
                     f"a task that adds to it will be refused at submit. Planner: plan a docs task that trims it "
                     f"(protocols/module-docs.md) before one needs room")
    for role in installed_agents(paths):
        f = agent_file(paths, role)
        if read(f) != agent_text(paths, role):
            rep.err(f"{paths.rel(f)}: out of date or hand-edited: run `mh sync`")


def run_checks(root: Path, base: str | None = None, no_git: bool = False, checks: str = "none") -> Report:
    """Guardian checks; then, only if they are green, the project checks (`checks`: none | fast | all)."""
    paths = Paths(root)
    rep = Report()
    git = Git(root, enabled=not no_git)
    if not no_git and not git.ok:
        rep.warn("not a git repository (or git missing): hash checks skipped")
    for p in engine_problems(paths.h, ignored_engine_files(git)):
        rep.err(p)
    if not paths.defaults.exists():
        return rep
    kind, what = data_problem(paths, git) or ("", "")
    if kind == "none" and (root / "BOOTSTRAP.md").exists():     # onboarding under way (or the source repo)
        if not paths.data.is_dir():
            return rep
    elif kind:
        rep.err(what)
        if kind != "engine":
            return rep
    for p in config_layers(paths)[2]:
        rep.err(p)
    cfg = load_config(paths)
    for p in ids_problems(paths, cfg):
        rep.err(p)
    check_files(paths, rep)
    data = load_state(paths, rep)
    if data is not None:
        if validate_schema(paths, data, rep):
            check_goals(paths, data, rep)
            check_state(paths, data, rep, git, cfg["limit"])
            check_views(paths, data, rep)
        if base:
            check_base_immutability(paths, data, base, git, rep)
    check_modules(paths, cfg, rep)
    check_growth(paths, cfg, rep)
    skills = load_skills(paths, rep)
    if data is not None:
        check_task_skills(paths, data, skills, rep)
    entries = check_registry(paths, rep)
    if checks != "none" and entries:
        if rep.errors:
            rep.warn(f"project checks ({paths.rel(paths.checks)}/) skipped: fix the guardian errors first")
        else:
            run_project_checks(paths, cfg, git, entries, checks, base, rep)
    return rep


def only_settings_staged(root: Path) -> bool:
    """Is this the pre-commit hook (git names the index it commits) of a commit with the project's config.toml and nothing else?"""
    if not os.environ.get("GIT_INDEX_FILE"):
        return False
    g = Git(root)
    staged = [x for x in g.run("diff", "--cached", "--name-only", "-z").stdout.split("\0") if x]
    return staged == [g.prefix() + Paths(root).rel(Paths(root).config)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="mharness deterministic guardian.")
    ap.add_argument("--root", default=str(ROOT_DEFAULT), help="repo root (default: two levels above this script)")
    ap.add_argument("--base", default=os.environ.get("MHARNESS_BASE_REF"),
                    help="git base ref (e.g. origin/main) to check that sealed work is immutable")
    ap.add_argument("--no-git", action="store_true", help="skip checks that need git")
    ap.add_argument("--strict", action="store_true", help="warnings count as errors")
    ap.add_argument("--checks", choices=["fast", "all", "none"],
                    help=f"project checks in {X}/checks/ (default: fast; all when --base is given)")
    ap.add_argument("--json", action="store_true", help="the result as JSON (errors and warnings with the path they name)")
    args = ap.parse_args(argv)
    args.json = args.json or os.environ.get("MH_JSON", "").strip() == "1"
    checks = args.checks or ("all" if args.base else "fast")

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"USAGE ERROR: {root} is not a directory", file=sys.stderr)
        return 2
    rep = run_checks(root, args.base, args.no_git, checks)
    if rep.errors and not argv and only_settings_staged(root):
        # a setting changed while an agent's work is half done: what is red there is not in this commit
        rel = Paths(root).rel(Paths(root).config)
        rep.warnings += [f"{e} (not in this commit)" for e in rep.errors if rel not in e]
        rep.errors[:] = [e for e in rep.errors if rel in e]
    if args.json:
        ok = not (rep.errors or (args.strict and rep.warnings))
        item = lambda m: {"path": (re.match(r"^([\w./-]+\.\w+|[\w.-]+/[\w./-]*)(?=[: ])", m) or [None, None])[1], "message": m}  # noqa: E731
        print(json.dumps({"ok": ok, "strict": args.strict, "errors": [item(e) for e in rep.errors],
                          "warnings": [item(w) for w in rep.warnings], "note": rep.note.strip() or None}, ensure_ascii=False))
        return 0 if ok else 1
    for w in rep.warnings:
        print(f"WARN: {w}")
    for e in rep.errors:
        print(f"ERROR: {e}")
    if rep.errors or (args.strict and rep.warnings):
        print(f"\nmharness check: FAIL ({len(rep.errors)} errors, {len(rep.warnings)} warnings)")
        return 1
    print(f"mharness check: OK ({len(rep.warnings)} warnings){rep.note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
