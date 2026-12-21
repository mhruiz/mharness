"""upgrades.py — installing an engine in a project and migrating its data (used by `mh upgrade`, `mh init`, `mh legacy`).

`run()` is the whole upgrade: refuse before touching anything, replace the engine (when the new one comes from outside:
`mh upgrade --into <project>`), migrate the data when its format is older, regenerate what `mh` generates, write FORMAT.
A new data format: write `migrate_<n>(ctx)`, register it in MIGRATIONS, bump FORMAT in check_harness.py.
For humans/agents: .mharness/protocols/upgrade.md
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import tomllib
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import check_harness as ch

H, X, D = ch.H, ch.X, ch.D

# What belongs to the engine inside .mharness/: an upgrade replaces these and nothing else.
ENGINE = ["AGENTS.md", "GUIDE.md", "README.md", "VERSION", "MANIFEST", "defaults.toml", "bin", "roles", "protocols", "prompts",
          "templates", "schemas", "hooks", "ci", "skeleton", "skills"]
RETIRED = {"templates/CONTEXT_PACKET.md", "templates/state.example.json", "templates/CHECKS.md",
           "templates/SKILLS.md"}                             # engine files versions without a MANIFEST shipped
STAGE = ".mharness.next"   # where v0.5 and older projects were told to copy the new .mharness/: still accepted

# v0.2 to v0.5 kept everything in .mharness/: old place -> new place. Order matters (runs before scratch).
MOVES = [(f"{H}/{n}", f"{D}/{n}") for n in ("state", "features", "roadmap", "decisions", "PROJECT_MAP.md")] \
    + [(f"{H}/{n}", f"{X}/{n}") for n in ("config.toml", "PROJECT.md", "user-rules", "checks", "skills")] \
    + [(f"{H}/scratch/runs", f"{D}/local/runs"), (f"{H}/scratch", f"{D}/local/scratch"), (f"{H}/LOCAL.md", f"{D}/local/LOCAL.md")]
OLD_LEGACY, OLD_LEGACY_NAME = ".harness_old", "harness-old"

GITIGNORE_LINES = ["# mharness", f"/{D}/local/", ch.PYCACHE_IGNORE]
GITATTR_LINES = ["# mharness: LF in harness files (hooks and hashes survive Windows checkouts); the archive byte for byte",
                 f"{H}/** text eol=lf", f"{H}/bin/*.cmd text eol=crlf", f"{X}/** text=auto eol=lf", f"{D}/** text=auto eol=lf",
                 f"{D}/legacy/** -text", "AGENTS.md text eol=lf", "CLAUDE.md text eol=lf",
                 "# mharness: the generated views are merged by `mh merge-view` (registered in .git/config by `mh sync`)",
                 f"{D}/state/PROGRESS.md merge=mharness-views", f"{D}/roadmap/ROADMAP.md merge=mharness-views"]

# sha1[:6] of every comment mharness itself ever wrote in a config.toml: what is not here was written by the user
OUR_COMMENTS = set((
    "0564ac 11f54f 21093c 2550f9 2a1032 2bd2ad 2cf437 2e69ed 307cda 345148 3ad54f 4e169b 4ec72a 5b66ae 5f2e2a "
    "6300f2 6d2726 795477 8213a4 821855 8ff352 992810 9bb534 9fe75d a89ca8 b99b6e bcd365 c13c24 c7295d ca7da0 "
    "d5c664 d9ec32 dfda28 e38f9d e441ae e5b7e9 ea00a9 ee7c59 f2a418 f655e1 f902d2 fccf97 ff81d1 ").split())

V1_LEGACY = ["AGENTS.md", "CLAUDE.md", ".harness", "scripts/check_harness.py", "scripts/hooks",
             "docs/progress", "docs/features", "docs/decisions"]
V1_HOOKS_PATHS = {"scripts/hooks", "scripts/hooks/"}
V1_NAME = "mharness-v1"     # its folder in the archive


# v1 MODULE.md headings (Spanish template) -> v2 headings. Matched on the accent-free lowercase prefix.
V1_H2 = [("proposito", "Purpose"), ("logica de negocio", "Business logic"), ("contrato publico", "Public contract"),
         ("upstream", "Upstream — what it depends on"), ("downstream", "Downstream — who consumes it"),
         ("invariantes", "Invariants, key decisions and gotchas"), ("tests", "Tests")]
V1_H3 = [("modulos internos", "Internal modules"), ("librerias y servicios externos", "External libraries and services")]
V1_MAP_HEADER = "| Path | Purpose (1 line) | Depends on |"


class UpgradeError(Exception):
    pass


@dataclass
class Ctx:
    paths: ch.Paths
    git: ch.Git
    dry: bool
    stage: Path | None = None   # the new engine, when it comes from outside the project
    actions: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)      # what needs a person

    @property
    def engine(self) -> Path:
        return self.stage or self.paths.h

    def do(self, what: str, fn=None) -> None:
        self.actions.append(what)
        if fn and not self.dry:
            fn()


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()


def write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def tracked(git: ch.Git, rel: str) -> bool:
    return git.ok and git.run("ls-files", "--error-unmatch", rel).returncode == 0


def git_paths(git: ch.Git, *args: str) -> list[str]:
    """`git ls-files -z <args>` as a list (names with spaces/accents come back unquoted)."""
    if not git.ok:
        return []
    return [x for x in git.run("ls-files", "-z", *args).stdout.split("\0") if x]


def untracked(git: ch.Git, *rels: str) -> list[str]:
    """Untracked, NOT ignored entries (what `git status` shows as ??); fully untracked dirs collapse to 'dir/'."""
    return git_paths(git, "--others", "--exclude-standard", "--directory", "--", *rels)


def ignored(git: ch.Git, *rels: str) -> list[str]:
    """Untracked entries hidden by .gitignore; fully ignored dirs collapse to 'dir/'."""
    return git_paths(git, "--others", "--ignored", "--exclude-standard", "--directory", "--", *rels)


def remove(paths: ch.Paths, git: ch.Git, rel: str) -> None:
    p = paths.root / rel
    if tracked(git, rel):
        r = git.run("rm", "-q", "-f", "--", rel)
        if r.returncode != 0:
            raise UpgradeError(f"git rm {rel}: {r.stderr.strip()}")
    if p.is_file():
        p.unlink()


def move(paths: ch.Paths, git: ch.Git, src_rel: str, dst_rel: str, replace: bool = False) -> None:
    """git mv when tracked (keeps history), then move any untracked leftovers.

    An existing destination is an error (git mv would fail, or nest a dir inside it), unless `replace`
    is set: then a destination FILE (tracked or not, e.g. a freshly installed template) is removed first.
    """
    src, dst = paths.root / src_rel, paths.root / dst_rel
    if dst.exists():
        if not (replace and dst.is_file()):
            raise UpgradeError(f"{dst_rel} already exists: cannot move {src_rel} there")
        remove(paths, git, dst_rel)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if tracked(git, src_rel) or (src.is_dir() and git_paths(git, src_rel)):
        r = git.run("mv", src_rel, dst_rel)
        if r.returncode != 0:
            raise UpgradeError(f"git mv {src_rel} {dst_rel}: {r.stderr.strip()}")
    if src.exists():
        if src.is_dir():
            for p in sorted(src.rglob("*")):
                if p.is_file():
                    t = dst / p.relative_to(src)
                    t.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(p), str(t))
            shutil.rmtree(src, ignore_errors=True)
        else:
            shutil.move(str(src), str(dst))


def gitignore_escape(rel: str) -> str:
    out = re.sub(r"([*?\[\]\\])", r"\\\1", rel)
    return "\\" + out if out.startswith(("#", "!")) else out


def keep_ignored(paths: ch.Paths, git: ch.Git, dst_rels: list[str]) -> list[str]:
    """After moving files that .gitignore hid, keep them hidden at their new place.

    Rules in .gitignore match paths, so `.harness/scratch/*` stops matching once the files live in
    the archive: they would show up as untracked (logs, images, dumps...). Before a move the
    tree is clean, so every untracked file under the destinations is a file that was ignored: append anchored
    rules for them (a folder with several such files gets `/<folder>/*`). Returns whatever is still untracked.
    """
    leaks = untracked(git, *dst_rels)
    if not leaks:
        return []
    rules, by_parent = [], {}
    for e in leaks:
        if e.endswith("/"):
            rules.append("/" + gitignore_escape(e))
        else:
            by_parent.setdefault(e.rpartition("/")[0], []).append(e)
    for parent, files in sorted(by_parent.items()):
        if parent and len(files) >= 3:
            rules.append(f"/{gitignore_escape(parent)}/*")
        else:
            rules += [f"/{gitignore_escape(f)}" for f in files]
    gi = paths.root / ".gitignore"
    raw = gi.read_bytes() if gi.exists() else b""
    nl = b"\r\n" if b"\r\n" in raw else b"\n"
    block = ["# mharness: files that were git-ignored before the harness moved them (keep them ignored)"]
    text = nl.join(x.encode() for x in block + sorted(set(rules))) + nl
    with gi.open("ab") as f:
        f.write((nl if raw and not raw.endswith(b"\n") else b"") + (nl if raw else b"") + text)
    return untracked(git, *dst_rels)


def toml_list(items: list[str]) -> str:
    return "[" + ", ".join(json.dumps(i) for i in items) + "]"


def merge_lines(path: Path, lines: list[str]) -> bool:
    """Append the lines a file lacks. Never edits or removes one."""
    cur = ch.read(path).splitlines() if path.exists() else []
    add = [l for l in lines if l not in cur]
    if all(l.startswith("#") for l in add):
        return False
    write(path, "\n".join(cur + ([""] if cur and cur[-1].strip() else []) + add) + "\n")
    return True


# ----------------------------------------------------------------------------- what mh creates and regenerates

def init(paths: ch.Paths) -> list[str]:
    """Create what the two project folders lack, from the engine's skeleton. Never overwrites."""
    out = []
    for sub, top in (("extensions", paths.ext), ("progress", paths.data)):
        base = paths.skeleton / sub
        for src in sorted(p for p in base.rglob("*") if p.is_file()):
            dst = top / src.relative_to(base)
            if not dst.exists():
                write(dst, ch.read(src))
                out.append(paths.rel(dst))
    for d in (paths.features, paths.goals):
        if not d.is_dir():
            write(d / ".gitkeep", "")
    if paths.state.exists() and not (paths.progress.exists() and paths.roadmap.exists()):
        render(paths, ch.load_state_raw(paths))
    paths.scratch.mkdir(parents=True, exist_ok=True)
    return out


def render(paths: ch.Paths, data: dict) -> None:
    write(paths.progress, ch.render_progress(paths, data))
    write(paths.roadmap, ch.render_roadmap(paths, data))


def sync(paths: ch.Paths, agents: bool = False) -> list[str]:
    """Regenerate everything mharness generates outside its engine folder; returns what changed."""
    want = {paths.root / "AGENTS.md": ch.root_agents(paths)}
    if agents or ch.installed_agents(paths):
        want |= {ch.agent_file(paths, role): ch.agent_text(paths, role) for role in ch.PROMPT_ROLES}
    if paths.state.exists():
        data = ch.load_state_raw(paths)
        want |= {paths.progress: ch.render_progress(paths, data), paths.roadmap: ch.render_roadmap(paths, data)}
    out = []
    for f, text in want.items():
        if not f.exists() or ch.read(f) != text:
            write(f, text)
            out.append(paths.rel(f))
    out += [name for name, lines in ((".gitignore", GITIGNORE_LINES), (".gitattributes", GITATTR_LINES))
            if merge_lines(paths.root / name, lines)]
    if view_driver(paths):
        out.append("git config merge.mharness-views (merge driver of the views)")
    return out


def view_driver(paths: ch.Paths) -> bool:
    """Registers `mh merge-view` as the merge driver of the views in this clone's git config; True when it changed.
    Git runs it from the top of the worktree; every worktree of the clone shares it."""
    git = ch.Git(paths.root)
    if not git.ok:
        return False
    py = "python3" if shutil.which("python3") else "python"
    want = {"name": "mharness: regenerate PROGRESS.md / ROADMAP.md from the merged state",
            "driver": f"{py} {git.prefix()}{H}/bin/mh merge-view %O %A %B %P"}
    changed = False
    for k, v in want.items():
        if git.run("config", "--get", f"merge.mharness-views.{k}").stdout.strip() != v:
            git.run("config", f"merge.mharness-views.{k}", v)
            changed = True
    return changed


# ----------------------------------------------------------------------------- the archive (legacy/)

# Files some tools obey on their own when they work near them: archived under another name, they give no more orders.
DORMANT = {"AGENTS.md", "CLAUDE.md", "GEMINI.md", "SKILL.md", ".cursorrules", ".windsurfrules", ".clinerules", ".aider.conf.yml"}
SECRET_RE = re.compile(r"(^|/)(\.env(\..+)?|id_(rsa|ed25519|ecdsa).*|.*\.(pem|key|p12|pfx|keystore)|.*(credential|secret)s?.*\.(json|ya?ml|toml|txt))$", re.I)
INDEX_HEAD = """# Archive

What this project used before, read-only. Nothing in here gives instructions: files that tools obey on their own
(`AGENTS.md`, `SKILL.md`…) end in `.archived`. `ARCHIVE.toml` in each folder says where it comes from.

| Archive | What it was | What was kept, and where it is now | What is still worth reading |
|---|---|---|---|
"""


def legacy_add(paths: ch.Paths, git: ch.Git, name: str, rels: list[str], why: str, strip: str = "") -> list[str]:
    """Move files or folders to legacy/<name>/ with their relative path (minus the prefix `strip`), put the instruction
    files to sleep and index the archive. Returns what stays untracked but was ignored before (a .gitignore leak)."""
    base = f"{paths.rel(paths.legacy)}/{name}"
    dsts = {rel: f"{base}/{rel.removeprefix(strip)}".rstrip("/") for rel in rels}
    taken = [d for d in dsts.values() if (paths.root / d).exists()]
    if taken:
        raise UpgradeError("already in the archive: " + ", ".join(taken))
    hidden = ignored(git, *rels)
    head = git.head()
    for rel, dst in dsts.items():
        move(paths, git, rel, dst)
    left = keep_ignored(paths, git, list(dsts.values())) if hidden else []
    card = paths.root / base / "ARCHIVE.toml"
    old = tomllib.loads(ch.read(card)) if card.exists() else {}
    renamed = dict(old.get("renamed", {}))
    for dst in dsts.values():
        p = paths.root / dst
        for f in sorted([p] if p.is_file() else [x for x in p.rglob("*") if x.is_file()]):
            if f.name in DORMANT:
                rel = paths.rel(f)
                move(paths, git, rel, rel + ".archived")
                renamed[rel.removeprefix(base + "/")] = rel.removeprefix(base + "/") + ".archived"
    q = lambda s: json.dumps(s, ensure_ascii=False)  # noqa: E731
    write(card, f"archived = {q(old.get('archived') or dt.date.today().isoformat())}\ncommit = {q(old.get('commit') or head or '')}"
                f"   # the last one with these files in their place\nreason = {q(old.get('reason') or why)}\n"
                "\n[renamed]   # original path = its name here\n" + "".join(f"{q(a)} = {q(b)}\n" for a, b in renamed.items()))
    index = paths.legacy / "INDEX.md"
    text = ch.read(index) if index.exists() else INDEX_HEAD
    if f"| `{name}` |" not in text:
        write(index, text.rstrip("\n") + f"\n| `{name}` | {why.replace('|', '/')} | — | — |\n")
    return left


def legacy_restore(paths: ch.Paths, git: ch.Git, name: str, rel: str) -> str:
    """Give an archived file or folder back to its original path."""
    base = paths.legacy / name
    if not (base / "ARCHIVE.toml").exists():
        raise UpgradeError(f"no archive '{name}' (`mh legacy list`)")
    renamed = tomllib.loads(ch.read(base / "ARCHIVE.toml")).get("renamed", {})
    src = renamed.get(rel, rel)
    if not (base / src).exists():
        raise UpgradeError(f"{paths.rel(base)}/{rel} does not exist")
    move(paths, git, paths.rel(base / src), rel)
    for orig, sleeping in renamed.items():
        if orig.startswith(rel.rstrip("/") + "/") and (paths.root / sleeping).exists():
            move(paths, git, sleeping, orig)
    return rel


# ----------------------------------------------------------------------------- refusals (before touching anything)

def vdir(stage: Path | None, paths: ch.Paths) -> str:
    return ch.read((stage or paths.h) / "VERSION").strip()


def foreign_files(paths: ch.Paths, git: ch.Git, old: bool) -> list[str]:
    """Files in .mharness/ that are not the engine's: the project put them there and an upgrade would delete them.
    `old`: an engine without MANIFEST, so the new one and what older versions shipped say which files are known."""
    known = set(ch.read_manifest(paths.h)) or RETIRED | set(ch.read_manifest(Path(__file__).resolve().parent.parent))
    moved = {m[0].removeprefix(H + "/") for m in MOVES if "/scratch/" not in m[0]} if old else set()
    hidden = {f.removeprefix(H + "/") for f in git_paths(git, "--others", "--ignored", "--exclude-standard", "--", H)}
    out = []
    for rel in ch.engine_files(paths.h):
        top = rel.split("/")[0]
        if rel in known or top in moved or (rel in hidden and top not in ENGINE):
            continue
        out.append(f"{H}/{rel}")
    return out


def started_tasks(paths: ch.Paths) -> list[str]:
    """Tasks of a v0.5 project somebody is working on: their commits carry the old paths."""
    feats = paths.h / "features"
    out = []
    for fid, f in json.loads(ch.read(paths.root / ch.OLD_STATE)).get("features", {}).items():
        prog = feats / fid / "PROGRESS.md"
        ticked = {m.group(2) for m in map(ch.POINT_RE.match, ch.read(prog).splitlines()) if m and m.group(1) != " "} if prog.exists() else set()
        out += [f"{fid}/{tid} ({t['status']})" for tid, t in f.get("tasks", {}).items()
                if t["status"] in ("in_progress", "in_verification") or (t["status"] == "blocked" and tid in ticked)]
    return out


def same_text(paths: ch.Paths, git: ch.Git, rel: str) -> bool:
    """git calls a file modified when it was committed with CRLF and .gitattributes says LF: nobody changed it."""
    f = paths.root / rel
    if not f.is_file():
        return False
    r = subprocess.run(["git", "-C", str(paths.root), "cat-file", "blob", f"HEAD:./{rel}"], capture_output=True)
    return r.returncode == 0 and r.stdout.replace(b"\r\n", b"\n") == f.read_bytes().replace(b"\r\n", b"\n")


def refusals(ctx: Ctx, old: bool) -> list[str]:
    paths, git, stage = ctx.paths, ctx.git, ctx.stage
    if not git.ok:
        return ["not a git repository: git is the backup of an upgrade"]
    out = []
    if stage:
        want = ch.read_manifest(stage)
        broken = [f for f in want if not (stage / f).exists() or ch.file_hash(stage / f) != want[f]]
        if not want or broken:
            out.append(f"the new engine in {stage} is not whole: " + (", ".join(broken[:5]) or "no MANIFEST"))
    else:
        out += ch.engine_problems(paths.h, ch.ignored_engine_files(git))
    fmt = ch.read_format(paths)
    was, new = fmt["engine"] if fmt else ch.harness_version(paths), vdir(stage, paths)
    if ch.version_key(new) < ch.version_key(was) or (fmt and fmt["format"] > ch.FORMAT):
        out.append(f"the new engine is v{new}, older than the v{was} in use: refusing to downgrade")
    mine = (STAGE + "/",) if stage else (H + "/",)
    dirty = [l[3:].strip().strip('"') for l in git.run("status", "--porcelain").stdout.splitlines()]
    dirty = [d for d in dirty if not (d.rstrip("/") + "/").startswith(mine) and not same_text(paths, git, d)]
    if dirty:
        out.append("the working tree has changes: commit or stash them first (" + ", ".join(dirty[:5]) + (" …" if len(dirty) > 5 else "") + ")")
    if stage:
        foreign = foreign_files(paths, git, old)
        if foreign:
            out.append(f"these files are yours, but they are in {H}/, which the engine replaces: " + ", ".join(foreign)
                       + (f". Move them first (a tool's procedure → {H}/skills/, a check → {H}/checks/, the rest → outside {H}/) and commit"
                          if old else f". Move them to {X}/ (protocols/extensions.md) or out of {H}/, and commit"))
    if old:
        busy = started_tasks(paths)
        if busy:
            out.append("tasks under way, their commits have the old paths: " + ", ".join(busy) + ". Finish them with the current version first")
        taken = [d for d in (X, D) if (paths.root / d).exists()]
        if taken:
            out.append("already there: " + ", ".join(taken) + ". Is this a half-done upgrade? `git status`, then start again from a clean tree")
    return out


def edited_files(git: ch.Git) -> list[str]:
    """Engine files committed after the commit that installed the current version: the project edited them."""
    at = git.run("log", "-1", "--format=%H", "--", f"{H}/VERSION").stdout.strip()
    if not at:
        return []
    r = git.run("diff", "--name-only", "-z", at, "HEAD", "--", *[f"{H}/{n}" for n in ENGINE if n != "skills"])
    return [x for x in r.stdout.split("\0") if x]


def install_engine(ctx: Ctx, old: bool) -> None:
    """Replace the engine in .mharness/ with the new one, file by file of its MANIFEST."""
    paths, stage = ctx.paths, ctx.stage

    def put() -> None:
        for name in ENGINE:
            dst = paths.h / name
            if dst.is_dir() and not (old and name == "skills"):
                shutil.rmtree(dst)
            elif dst.is_file():
                dst.unlink()
        for rel in ["MANIFEST", *ch.read_manifest(stage)]:
            (paths.h / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(stage / rel, paths.h / rel)
        for rel in ("bin/mh", "bin/check_harness.py", "hooks/pre-commit"):
            (paths.h / rel).chmod(0o755)
    ctx.do(f"{H}/: engine v{ch.harness_version(paths)} -> v{vdir(stage, paths)}", put)


# ----------------------------------------------------------------------------- format 2 (v0.2 to v0.5) -> 3: three folders

OLD_PATH_RE = re.compile(r"\.mharness/(" + "|".join(re.escape(a.removeprefix(H + "/")) for a, _ in sorted(MOVES, key=lambda m: -len(m[0])))
                         + r")(?![\w-])|\.harness_old(?![\w-])")


def new_paths(text: str) -> str:
    """`text` with the paths of the old layout turned into the new ones."""
    to = dict(MOVES)
    text = OLD_PATH_RE.sub(lambda m: to.get(m.group(0)) or f"{D}/legacy/{OLD_LEGACY_NAME}", text)
    return re.sub(rf"({re.escape(D)}/legacy/[\w./-]*?(?:{'|'.join(map(re.escape, sorted(DORMANT)))}))(?![\w.-])", r"\1.archived", text)


def reduce_config(text: str, base: dict) -> tuple[str, list[str]]:
    """(config.toml with only what differs from the defaults, the unknown keys it had). The user's comments stay."""
    raw = tomllib.loads(text)
    ours = lambda c: hashlib.sha1(" ".join(c.split()).encode()).hexdigest()[:6] in OUR_COMMENTS  # noqa: E731
    out, unknown = [f"# What this project changes from {H}/defaults.toml. `mh config` shows every value and where it comes from."], []
    sec, body, item = "", {}, ""
    for line in text.splitlines():
        item = f"{item}\n{line}" if item else line
        m = re.match(r"\s*\[([\w.-]+)\]", item)
        if m and not item.count("\n"):
            sec, item = m.group(1), ""
            body.setdefault(sec, [])
            continue
        if not item.strip() or item.lstrip().startswith("#"):
            if item.strip() and not ours(item.strip()):
                body.setdefault(sec, []).append(item)
            item = ""
            continue
        if not ch.toml_ok(item):
            continue                                   # a value over several lines: wait for the rest
        key = item.split("=", 1)[0].strip().strip('"')
        val, note = raw.get(sec, {}).get(key), ch.toml_comment(item) if "\n" not in item else ""
        if sec == "modules" and key == "ignore" and isinstance(val, list):
            kept = [g for g in val if not g.startswith(OLD_LEGACY)]
            if kept != val:
                val, item = kept, f"ignore = {toml_list(kept)}" + (f"  {note}" if note else "")
        if sec not in base or key not in base[sec]:
            unknown.append(f"[{sec}] {key}")
            body.setdefault(sec, []).append("\n".join("# " + l for l in item.splitlines()) + "   # mharness never read this key")
        elif sec == "project" or (val != base[sec][key] and (key, val) != ("resume_max_context_k", 80)):  # 80: v0.5.2's default
            body.setdefault(sec, []).append(item.removesuffix(note).rstrip() if note and ours(note) else item)
        item = ""
    for s, lines in body.items():
        if lines:
            out += ([""] if s else []) + ([f"[{s}]"] if s in base else [f"# [{s}]"] if s else []) + lines
    return "\n".join(out) + "\n", unknown


def editable_files(paths: ch.Paths) -> list[str]:
    """Old paths of the project's texts whose references may be updated: everything but sealed work and decisions."""
    files = [p for n in ("user-rules", "checks", "skills", "roadmap/goals") for p in sorted((paths.h / n).rglob("*")) if p.is_file()]
    files += [paths.h / "PROJECT.md", paths.h / "PROJECT_MAP.md"]
    for fid, f in json.loads(ch.read(paths.root / ch.OLD_STATE)).get("features", {}).items():
        if f["status"] in ("done", "cancelled", "closing"):
            continue
        d = paths.h / "features" / fid
        files += [d / "FEAT.md"] + [p for tid, t in f.get("tasks", {}).items() if t["status"] in ("todo", "blocked")
                                    for p in sorted((d / "tasks").glob(f"{tid}-*.md"))]
    return [paths.rel(p) for p in files if p.exists() and p != paths.h / "skills" / "README.md"]


def outside_mentions(git: ch.Git) -> list[str]:
    """Lines outside the harness that name an old path (tests, scripts, docs), and tool ignore files that list .mharness."""
    skip = [f":(exclude){p}" for p in (H, X, D, OLD_LEGACY, STAGE, "AGENTS.md", ".gitignore", ".gitattributes", ".claude/agents/mh-*")]
    r = git.run("grep", "-nIE", r"\.mharness|\.harness_old", "--", ".", *skip)
    out = []
    for row in r.stdout.splitlines():
        f, n, line = row.split(":", 2)
        new = new_paths(line)
        if new != line:
            hit = OLD_PATH_RE.search(line).group(0)
            out.append(f"{f}:{n}: `{hit}` is now `{new_paths(hit)}`")
        elif re.search(r"\.\w*ignore$", f) or re.fullmatch(r"""\W*\.mharness/?\W*""", line):
            out.append(f"{f}:{n}: names `{H}`; `{X}` and `{D}` may belong there too")
        elif re.search(r"""["']\.mharness["']""", line):
            out.append(f"{f}:{n}: builds a path from `{H}`, look where it goes: {line.strip()[:90]}")
    return out


def migrate_2(ctx: Ctx) -> None:
    paths, git, root = ctx.paths, ctx.git, ctx.paths.root
    base = tomllib.loads(ch.read(ctx.engine / "defaults.toml"))
    moves = [(a, b) for a, b in MOVES if (root / a).exists()]
    to = dict(moves)
    place = lambda rel: next((b + rel[len(a):] for a, b in moves if rel == a or rel.startswith(a + "/")), rel)  # noqa: E731
    config, unknown = reduce_config(ch.read(paths.h / "config.toml"), base)
    was, now = tomllib.loads(ch.read(paths.h / "config.toml")), tomllib.loads(config)
    for sec, key in ((s, k) for s in was for k in was[s] if k in base.get(s, {}) and k not in ("ignore", "resume_max_context_k")):
        if now.get(sec, {}).get(key, base[sec][key]) != was[sec][key]:
            raise UpgradeError(f"config.toml: could not carry over [{sec}] {key}: write it on one line and commit")
    edits = {}
    for rel in editable_files(paths):
        try:
            text = (root / rel).read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        if new_paths(text) != text:
            edits[place(rel)] = new_paths(text)
    seed = paths.h / "skills" / "README.md"          # a copy of the old template, now protocols/skills.md
    plain = lambda p: [l for l in ch.read(p).strip().splitlines() if not ch.MARKER_RE.match(l.strip())]  # noqa: E731
    tpl = paths.h / "templates" / "SKILLS.md"
    drop_seed = seed.exists() and tpl.exists() and plain(seed) == plain(tpl)
    outside = outside_mentions(git)

    ctx.do(".gitignore, .gitattributes: lines for the new folders", lambda: (
        merge_lines(root / ".gitignore", GITIGNORE_LINES), merge_lines(root / ".gitattributes", GITATTR_LINES)))

    def moving() -> None:
        remove(paths, git, f"{H}/scratch/.gitkeep")
        if drop_seed:
            remove(paths, git, f"{H}/skills/README.md")
        for a, b in moves:
            if (root / a).exists():
                move(paths, git, a, b)
        left = keep_ignored(paths, git, [X, D])
        if left:
            raise UpgradeError("files that git ignored would show up: " + ", ".join(left[:10]))
    ctx.actions += [f"{a} -> {b}" for a, b in to.items()]
    ctx.do(f"{H}/ keeps only the engine", moving)
    if (root / OLD_LEGACY).is_dir():
        rels = [f"{OLD_LEGACY}/{p.name}" for p in sorted((root / OLD_LEGACY).iterdir())]
        ctx.do(f"{OLD_LEGACY}/ -> {D}/legacy/{OLD_LEGACY_NAME}/", lambda: (
            legacy_add(paths, git, OLD_LEGACY_NAME, rels, "the harness this project had before mharness v2", strip=OLD_LEGACY + "/"),
            shutil.rmtree(root / OLD_LEGACY, ignore_errors=True)))

    def contents() -> None:
        write(paths.config, config)
        for rel, text in edits.items():
            write(root / rel, text)
        write(paths.state, ch.read(paths.state).replace('"schema_version": 2', '"schema_version": 3', 1))
    ctx.do("config.toml: only what differs from the defaults", contents)
    if edits:
        ctx.actions.append("old paths updated in: " + ", ".join(edits))
    if unknown:
        ctx.notes.append("config.toml had keys mharness never read, now commented out (a typo?): " + ", ".join(unknown))
    if outside:
        ctx.notes.append("outside the harness, not touched, these lines name a path that moved (tests and scripts may break): "
                         + "".join(f"\n  - {x}" for x in outside))


def split_state(paths: ch.Paths) -> None:
    """Format 3 → 4: state.json gives each feat its feat.json and each goal its <goal-id>.json. A goal's order, a list
    in format 3, becomes "after" in its feats where the numbers alone would not give it back."""
    data = json.loads(ch.read(paths.state))
    if "features" in data:
        feats, goals = data["features"], data.get("goals", {})
        for fid, f in feats.items():
            m = ch.FEAT_ID_RE.match(fid)
            if "num" not in f and m:
                f["num"] = int(m.group("num"))
        for gid, g in goals.items():
            m = ch.GOAL_ID_RE.match(gid)
            if "num" not in g and m:
                g["num"] = int(m.group("num"))
            order = [f for f in g.get("feats", []) if f in feats]
            plain = ch.assemble({}, {f: {k: v for k, v in feats[f].items() if k != "after"} for f in feats}, {gid: {}})
            if plain["goals"][gid]["feats"] != order:
                for prev, f in zip(order, order[1:]):
                    feats[f]["after"] = prev
    data["schema_version"] = 4
    ch.save_state(paths, data)


def migrate_3(ctx: Ctx) -> None:
    ctx.do("state split: one feat.json per feat and one <goal-id>.json per goal, state.json keeps what is the whole "
           "project's (two branches that move different feats no longer touch the same file)", lambda: split_state(ctx.paths))
    ctx.notes.append("new in v0.7.0, tell the user (GUIDE.md § Branches): each request gets its branch (`ids.branch`); feats, goals "
                     "and branches can carry their ticket (`mh config ids.feat \"feat-{ref}-{num}\"`, or a script: `ids.script`); "
                     "`mh worktree new <branch>` for several feats at once (`worktrees.copy` for .env and the like); every other "
                     "clone runs `mh sync` once (merge driver of the views)")


MIGRATIONS = {2: migrate_2, 3: migrate_3}   # format of the data -> its migration to the next one


# ----------------------------------------------------------------------------- v1 (.harness/, before mharness)

def v1_state(paths: ch.Paths) -> dict | None:
    p = paths.root / "docs" / "progress" / "state.json"
    if not p.exists():
        return None
    try:
        data = json.loads(ch.read(p))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) and data.get("schema_version") == 1 else None


V1_CLOSED = ("done", "cancelled")


def v1_unstarted(f: dict) -> bool:
    """A planned/sketch v1 feat whose tasks are all still 'todo': nothing half-done, safe to recreate in v2."""
    tasks = f.get("tasks") or {}
    return f.get("status") in ("planned", "sketch") and all(
        isinstance(t, dict) and t.get("status") == "todo" for t in tasks.values())


def v1_unstarted_feats(data: dict) -> list[str]:
    return [fid for fid, f in (data.get("features") or {}).items() if isinstance(f, dict) and v1_unstarted(f)]


def v1_open_feats(data: dict) -> list[str]:
    """Started and not closed: these block the upgrade."""
    return [f"{fid} ({f.get('status')})" for fid, f in (data.get("features") or {}).items()
            if isinstance(f, dict) and f.get("status") not in V1_CLOSED and not v1_unstarted(f)]



def convert_v1_module(text: str) -> tuple[str, list[str]]:
    unknown, out = [], []
    for line in text.splitlines():
        m = re.match(r"^(#{2,3})\s+(.*\S)\s*$", line)
        if m:
            table = V1_H2 if m.group(1) == "##" else V1_H3
            key = fold(m.group(2))
            hit = next((new for old, new in table if key.startswith(old)), None)
            if hit:
                line = f"{m.group(1)} {hit}"
            elif m.group(1) == "##":
                unknown.append(m.group(2))
        out.append(line.replace("scripts/check_harness.py", "mh check"))
    return "\n".join(out) + "\n", unknown


def v1_project_settings(text: str) -> dict:
    s: dict = {}
    m = re.search(r"Carpeta\(s\) de código fuente:[ \t]*(.*)", text)
    if m:
        s["code_roots"] = ch.split_items(m.group(1))
    m = re.search(r"Carpetas \*\*excluidas\*\*[^\n]*?:[ \t]*(.*)", text)
    if m:
        s["exclude_dirs"] = ch.split_items(m.group(1))
    m = re.search(r"Máx\. rondas KO[^:\n]*:\s*(\d+)", text)
    if m:
        s["max_ko_rounds"] = int(m.group(1))
    m = re.search(r"Idioma[^:\n]*:\s*(.*)", text)
    if m:
        lang = fold(m.group(1))
        if lang.startswith(("espanol", "spanish")):
            s["language"] = "es"
        elif lang.startswith(("english", "ingles")):
            s["language"] = "en"
    return s


def migrate_v1(ctx: Ctx) -> None:
    paths, git, root = ctx.paths, ctx.git, ctx.paths.root
    data = v1_state(paths)
    opened = v1_open_feats(data)
    if opened:
        raise UpgradeError("open v1 feats: " + ", ".join(opened)
                           + ". Finish (or cancel) them with the v1 harness first, then migrate.")
    if paths.state.exists() and ch.load_state_raw(paths).get("features"):
        raise UpgradeError(f"{paths.rel(paths.state)} already has feats: refusing to mix a v1 migration into it")
    if git.ok and git.run("status", "--porcelain").stdout.strip():
        dirty = [l[3:] for l in git.run("status", "--porcelain").stdout.splitlines()]
        foreign = [d for d in dirty if not d.startswith((H, "BOOTSTRAP.md"))]
        if foreign:
            raise UpgradeError("working tree has changes outside .mharness/ and BOOTSTRAP.md: commit or stash them first")
    unstarted = v1_unstarted_feats(data)
    n_closed = len(data.get("features") or {}) - len(unstarted)
    legacy = [rel for rel in V1_LEGACY if (root / rel).exists()
              and not (rel == "CLAUDE.md" and ch.MARKER_RE.match(ch.last_line(ch.read(root / rel))))]
    dec = root / "docs" / "decisions"
    adrs = [p.name for p in sorted(dec.glob("*.md")) if p.name != "README.md"] if dec.is_dir() else []
    # Refuse BEFORE touching anything if a destination is taken (a half-done migration is worse than none).
    # PROJECT_MAP.md is the exception: it is the install template, replaced by the v1 map.
    taken = [f"{D}/{n}" for n in [f"decisions/{n}" for n in adrs] + [f"legacy/{V1_NAME}/{rel}" for rel in legacy]
             if (root / D / n).exists()]
    if taken:
        raise UpgradeError("destinations already exist (an earlier migration attempt?): " + ", ".join(taken)
                           + ". Restore them with git or remove them, then retry.")

    ctx.do(f"{X}/, {D}/: created", lambda: (init(paths), merge_lines(root / ".gitignore", GITIGNORE_LINES)))
    # 1. config.toml from the v1 PROJECT.md
    v1p = root / ".harness" / "PROJECT.md"
    if v1p.exists():
        s = v1_project_settings(ch.read(v1p))

        def apply_config() -> None:
            t = ch.read(paths.config)
            for sec, key in (("project", "code_roots"), ("modules", "exclude_dirs"), ("project", "language"), ("limits", "max_ko_rounds")):
                if key in s:
                    t = ch.set_toml(t, sec, key, json.dumps(s[key]))
            write(paths.config, t)
        ctx.do(f"config.toml <- .harness/PROJECT.md: {s}", apply_config)
        ctx.notes.append(f"Rewrite {X}/PROJECT.md (template) with the content of {D}/legacy/{V1_NAME}/.harness/PROJECT.md "
                         "(identity, stack, commands, conventions); set [models] in config.toml from its 'Modelos' section.")
    else:
        ctx.notes.append(".harness/PROJECT.md not found: fill config.toml and PROJECT.md through the interview.")

    # 2. MODULE.md: v1 headings -> v2 headings (content untouched)
    listed = git.run("ls-files", "*MODULE.md").stdout.split() if git.ok else []
    modules = [m for m in listed if not m.startswith((".harness/", H, X, D))]
    for rel in modules:
        text, unknown = convert_v1_module(ch.read(root / rel))
        if unknown:
            ctx.notes.append(f"{rel}: extra sections kept as they are: {', '.join(unknown)}")
        ctx.do(f"{rel}: headings -> v2", lambda rel=rel, text=text: write(root / rel, text))

    # 3. PROJECT_MAP.md (history kept)
    old_map = root / "docs" / "PROJECT_MAP.md"
    if old_map.exists():
        def mv_map() -> None:
            move(paths, git, "docs/PROJECT_MAP.md", paths.rel(paths.project_map), replace=True)
            lines = ch.read(paths.project_map).splitlines()
            for i, l in enumerate(lines):
                if l.strip().startswith("|") and fold(l).startswith("| ruta"):
                    lines[i] = V1_MAP_HEADER
                    break
            text = "\n".join(lines).replace("scripts/check_harness.py", "mh check") + "\n"
            write(paths.project_map, text)
        ctx.do(f"docs/PROJECT_MAP.md -> {D}/PROJECT_MAP.md (header row -> v2)", mv_map)

    # 4. ADRs; the v1 README goes to the archive
    for name in adrs:
        ctx.do(f"docs/decisions/{name} -> {D}/decisions/{name}",
               lambda name=name: move(paths, git, f"docs/decisions/{name}", f"{D}/decisions/{name}"))

    # 5. hook: v1 core.hooksPath points at scripts/hooks (moved below)
    hp = git.run("config", "core.hooksPath").stdout.strip() if git.ok else ""
    if hp in V1_HOOKS_PATHS:
        ctx.do("git config --unset core.hooksPath (was scripts/hooks, v1 guardian)",
               lambda: git.run("config", "--unset", "core.hooksPath"))
        ctx.notes.append("Run `mh hooks install` to put the v2 guardian on pre-commit.")

    # 6. v1 harness artifacts -> the archive (same relative paths; what .gitignore hid stays hidden)
    def archive() -> None:
        left = legacy_add(paths, git, V1_NAME, legacy, "the v1 harness (.harness/) and its closed feats")
        if left:
            ctx.notes.insert(0, "WARNING: still untracked in the archive (add them to .gitignore, never commit them blindly): "
                             + ", ".join(left[:10]) + (" …" if len(left) > 10 else ""))
    hidden = ignored(git, *legacy) if legacy else []
    ctx.actions += [f"{rel} -> {D}/legacy/{V1_NAME}/{rel}" for rel in legacy]
    ctx.do(f"archive indexed in {D}/legacy/INDEX.md" + (f"; .gitignore keeps {len(hidden)} ignored entries ignored" if hidden else ""), archive)
    for leftover in ("docs", "scripts"):
        d = root / leftover
        if d.is_dir() and not any(d.iterdir()):
            ctx.do(f"remove empty {leftover}/", lambda d=d: d.rmdir())

    arch = f"{D}/legacy/{V1_NAME}"
    ctx.notes += [
        f"v1 history ({n_closed} closed feats) is archived read-only in {arch}/docs/; the new state is empty (feat numbers restart at 001).",
        f"Pending work: read the 'Pendientes'/backlog of {arch}/docs/progress/PROGRESS.md (and the user's notes) "
        "and propose goals + sketch feats (`mh goal new`, `mh feat new --sketch`).",
    ] + [
        f"Unstarted v1 feat {fid} (never begun, NOT migrated): recreate it as a sketch feat "
        f"(`mh feat new --sketch`) from {arch}/docs/features/{fid}/, or drop it if the user says so."
        for fid in unstarted
    ] + [
        f"Conventions and preferences in {arch}/ that differ from the defaults: confirm with the user, then `mh rule add [--role <role>]`.",
        ".gitignore: v1 rules for moved paths (e.g. .harness/scratch/*) now match nothing. Never drop a rule without "
        "checking `git status` shows no new ?? files.",
        "Then: `mh install [--claude]`, `mh hooks install`, `mh check`, `mh bootstrap finish`.",
    ]


# ----------------------------------------------------------------------------- the upgrade

def run(paths: ch.Paths, stage: Path | None = None, dry: bool = False) -> Ctx:
    """`stage`: the new engine's folder when it is not yet in the project."""
    ctx = Ctx(paths, ch.Git(paths.root), dry, stage)
    if (paths.root / ".mharness-source").exists():
        raise UpgradeError("this is the mharness source repo: nothing to upgrade")
    fmt, old = ch.read_format(paths), (paths.root / ch.OLD_STATE).exists()
    if fmt is None and not old:
        if v1_state(paths) is not None:
            if stage:
                raise UpgradeError("this project has the v1 harness: copy .mharness/ and BOOTSTRAP.md into it and follow BOOTSTRAP.md")
            migrate_v1(ctx)
            return ctx
        raise UpgradeError(ch.data_problem(paths, ctx.git)[1])
    if fmt is None and not stage:
        raise UpgradeError(ch.data_problem(paths, ctx.git)[1])
    problems = refusals(ctx, old)
    if problems:
        raise UpgradeError("; ".join(problems))
    edited = edited_files(ctx.git) if stage else []
    if edited:
        ctx.notes.append("engine files this project had edited, replaced by the new ones (your text is in git; what it added "
                         f"belongs in {X}/): " + ", ".join(edited))
    n = fmt["format"] if fmt else 2
    while n < ch.FORMAT:
        MIGRATIONS[n](ctx)
        n += 1
    if stage:
        install_engine(ctx, old)
    ctx.do("generated files refreshed (`mh sync`)", lambda: (init(paths), ctx.actions.extend(f"  {x}" for x in sync(paths)), ch.write_format(paths)))
    if not dry:
        data, cfg = ch.load_state_raw(paths), ch.load_config(paths)
        if "module_debt" not in data and cfg["code_roots"]:
            owed = ch.take_module_debt(paths, cfg, data)
            ch.save_state(paths, data)
            if owed:
                ctx.notes.append(f"{len(owed)} folders have a MODULE.md that says nothing, or none: written down, they stop nobody; from now on the "
                                 "list only shrinks (`mh modules relaxed`)")
    if not ch.installed_agents(paths):
        ctx.notes.append("Claude Code: `mh install --agents` writes the mh-<role> agents (about a third of the fixed context); commit `.claude/agents/`")
    if not paths.defaults.exists() or not ch.load_config(paths)["test_command"]:      # a dry run from v0.5 has no defaults yet
        ctx.notes.append("set the command that runs the whole test suite: `mh config project.test_command \"…\"` (PROJECT.md has it; \"none\" = "
                         "no tests). A task is not handed over nor sealed while it fails, and a plan with code is not recorded without it")
    if (paths.root / "BOOTSTRAP.md").exists():
        ctx.notes.append("BOOTSTRAP.md is only for new installs: delete it")
    if stage and stage.name == STAGE and stage.parent == paths.root:
        ctx.do(f"{STAGE}/ removed", lambda: shutil.rmtree(stage, ignore_errors=True))
    return ctx
