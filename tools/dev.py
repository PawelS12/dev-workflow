#!/usr/bin/env python3
"""dev-workflow command line tool.

Commands:
  check         validate the current branch: name, commit messages, changelog fragments
  commit-msg    validate a commit message file (used by the commit-msg hook)
  install-hook  install the commit-msg hook in the current repository
  release       prepare a release branch: version files, CHANGELOG.md, consumed fragments
  tag           after the release Pull Request is merged: annotated tag on main

Python 3.11+ standard library only. See docs/workflow.md and docs/adr/ in dev-workflow.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

CONFIG_PATH = Path(".dev-workflow") / "config.toml"
FRAGMENTS_DIR = Path(".changes") / "unreleased"
CHANGELOG_PATH = Path("CHANGELOG.md")

NONE, PATCH, MINOR, MAJOR = range(4)
BUMP_NAMES = {NONE: "none", PATCH: "patch", MINOR: "minor", MAJOR: "major"}

COMMIT_TYPES = ("feat", "fix", "refactor", "perf", "docs", "test", "ci", "chore")
OTHER = "other"  # changes whose title does not follow Conventional Commits

# Commit and fragment types that change the version.
TYPE_BUMP = {"feat": MINOR, "fix": PATCH, "perf": PATCH, "refactor": PATCH}
# Changelog sections in the order they appear (ADR 0008).
SECTION_TITLES = {
    "feat": "Features (feat)",
    "fix": "Fixes (fix)",
    "perf": "Performance (perf)",
    "refactor": "Refactoring (refactor)",
    "docs": "Documentation (docs)",
    "test": "Tests (test)",
    "ci": "CI (ci)",
    "chore": "Chores (chore)",
    OTHER: "Other changes",
}
FRAGMENT_REQUIRED = ("feat", "fix")
MAX_SUBJECT_LENGTH = 72
BRANCH_RE = re.compile(rf"^(?P<type>{'|'.join(COMMIT_TYPES)})/[a-z0-9]+(?:[-.][a-z0-9]+)*$")
FIXUP_PREFIXES = ("fixup! ", "squash! ", "amend! ")
SCISSORS = "------------------------ >8 ------------------------"
HOOK_MARKER = "# Installed by dev-workflow"

COMMIT_RE = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[^()\r\n]*)\))?(?P<bang>!)?: (?P<description>\S.*)$"
)
BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE: ", re.MULTILINE)
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
TAG_RE = re.compile(r"^v(\d+\.\d+\.\d+)$")
RELEASE_HEADING_RE = re.compile(r"^## \[(\d+\.\d+\.\d+)\] - \d{4}-\d{2}-\d{2}[ \t]*$", re.MULTILINE)
UNRELEASED_RE = re.compile(r"^## \[Unreleased\][^\n]*\n", re.MULTILINE)
RELEASE_SUBJECT_RE = re.compile(r"^chore\(release\): v\d+\.\d+\.\d+\b")
PR_REF_RE = re.compile(r" \(#(\d+)\)$")
GITHUB_REMOTE_RE = re.compile(r"^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([\w.-]+/[\w.-]+?)(?:\.git)?/?$")
SHORT_SHA = 7

CHANGELOG_INTRO = """All changes to this project: one entry per merged Pull Request, grouped by type
([Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/)).
Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
"""
# The intro written before ADR 0008; replaced by CHANGELOG_INTRO at the next release.
LEGACY_CHANGELOG_INTRO = """All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
"""
CHANGELOG_HEADER = f"# Changelog\n\n{CHANGELOG_INTRO}\n## [Unreleased]\n"


class DevError(Exception):
    """An error reported to the user without a traceback."""


# --------------------------------------------------------------------------- versions


Version = tuple[int, int, int]


def parse_version(text: str) -> Version:
    match = SEMVER_RE.match(text)
    if not match:
        raise DevError(f"invalid version {text!r}, expected X.Y.Z")
    return int(match[1]), int(match[2]), int(match[3])


def format_version(version: Version) -> str:
    return ".".join(str(part) for part in version)


def next_version(current: Version, bump: int) -> Version:
    major, minor, patch = current
    if bump == MAJOR and major == 0:
        bump = MINOR  # breaking changes bump MINOR while in 0.x
    if bump == MAJOR:
        return major + 1, 0, 0
    if bump == MINOR:
        return major, minor + 1, 0
    if bump == PATCH:
        return major, minor, patch + 1
    return current


# --------------------------------------------------------------------------- commits


@dataclass(frozen=True)
class Commit:
    type: str
    scope: str | None
    description: str
    breaking: bool


def parse_commit(message: str) -> Commit | None:
    """Parse a Conventional Commits message; return None if it does not follow the format."""
    lines = message.strip().splitlines()
    if not lines:
        return None
    match = COMMIT_RE.match(lines[0].strip())
    if not match:
        return None
    body = "\n".join(lines[1:])
    return Commit(
        type=match["type"],
        scope=match["scope"],
        description=match["description"],
        breaking=bool(match["bang"]) or bool(BREAKING_FOOTER_RE.search(body)),
    )


def commit_problems(message: str) -> list[str]:
    """Problems with a commit message against docs/workflow.md; empty if it is valid."""
    lines = message.strip().splitlines()
    subject = lines[0].strip() if lines else ""
    commit = parse_commit(message)
    if commit is None:
        return [f"{subject!r}: expected '<type>[(<scope>)][!]: <description>' with type one of {', '.join(COMMIT_TYPES)}"]
    problems = []
    if commit.type not in COMMIT_TYPES:
        problems.append(f"{subject!r}: unknown type {commit.type!r}, expected one of {', '.join(COMMIT_TYPES)}")
    if len(subject) > MAX_SUBJECT_LENGTH:
        problems.append(f"{subject!r}: {len(subject)} characters, at most {MAX_SUBJECT_LENGTH}")
    if commit.description[:1].isupper():
        problems.append(f"{subject!r}: start the description with a lowercase letter")
    if subject.endswith("."):
        problems.append(f"{subject!r}: no period at the end")
    if len(lines) > 1 and lines[1].strip():
        problems.append(f"{subject!r}: leave the second line empty, between the subject and the body")
    return problems


def clean_message(raw: str) -> str:
    """The commit message as git stores it: without comment lines and the verbose diff."""
    lines = []
    for line in raw.replace("\r\n", "\n").split("\n"):
        if line.startswith("#") and SCISSORS in line:
            break
        if not line.startswith("#"):
            lines.append(line)
    return "\n".join(lines).strip()


# --------------------------------------------------------------------------- fragments


@dataclass(frozen=True)
class Fragment:
    path: Path
    type: str
    breaking: bool
    text: str


def parse_fragment(path: Path) -> Fragment:
    content = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", content, re.DOTALL)
    if not match:
        raise DevError(f"{path}: expected front matter between '---' lines")
    meta: dict[str, str] = {}
    for line in match[1].splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise DevError(f"{path}: invalid front matter line {line!r}")
        meta[key.strip()] = value.strip()
    unknown = set(meta) - {"type", "breaking"}
    if unknown:
        raise DevError(f"{path}: unknown front matter keys: {', '.join(sorted(unknown))}")
    kind = meta.get("type", "")
    if kind not in COMMIT_TYPES:
        raise DevError(f"{path}: type must be one of {', '.join(COMMIT_TYPES)}, got {kind!r}")
    breaking = meta.get("breaking", "false").lower()
    if breaking not in ("true", "false"):
        raise DevError(f"{path}: breaking must be true or false, got {breaking!r}")
    text = match[2].strip()
    if not text:
        raise DevError(f"{path}: the description is empty")
    return Fragment(path=path, type=kind, breaking=breaking == "true", text=text)


def load_fragments(root: Path) -> list[Fragment]:
    directory = root / FRAGMENTS_DIR
    if not directory.is_dir():
        return []
    return [parse_fragment(path) for path in sorted(directory.glob("*.md"))]


def compute_bump(messages: list[str], fragments: list[Fragment]) -> int:
    bump = NONE
    for message in messages:
        commit = parse_commit(message)
        if commit is None:
            continue
        bump = max(bump, MAJOR if commit.breaking else TYPE_BUMP.get(commit.type, NONE))
    for fragment in fragments:
        bump = max(bump, MAJOR if fragment.breaking else TYPE_BUMP.get(fragment.type, NONE))
    return bump


# --------------------------------------------------------------------------- changelog


@dataclass(frozen=True)
class Entry:
    """One line of the changelog: a merged Pull Request, a direct commit or a fragment."""

    type: str
    text: str
    breaking: bool = False
    ref: str | None = None  # "#12" when the change came through a Pull Request
    sha: str | None = None  # the merge commit of the Pull Request, or the direct commit


@dataclass(frozen=True)
class Stats:
    pull_requests: int
    commits: int
    first: str | None  # date of the first commit of the release, YYYY-MM-DD
    last: str | None


def entry_from_title(message: str, ref: str | None) -> Entry:
    """A changelog entry from a commit message; the PR reference is moved out of the text."""
    subject = message.strip().splitlines()[0] if message.strip() else ""
    commit = parse_commit(message)
    if commit is None or commit.type not in COMMIT_TYPES:
        return Entry(OTHER, PR_REF_RE.sub("", subject), False, ref)
    text = PR_REF_RE.sub("", commit.description)
    if commit.scope:
        text = f"**{commit.scope}:** {text}"
    return Entry(commit.type, text, commit.breaking, ref)


def added_fragment_paths(root: Path, sha: str, parents: list[str]) -> list[str]:
    directory = FRAGMENTS_DIR.as_posix()
    if parents:
        output = git(root, "diff", "--name-only", "--diff-filter=A", parents[0], sha, "--", directory)
    else:
        output = git(root, "show", "--name-only", "--diff-filter=A", "--format=", sha, "--", directory)
    return [path for path in output.split() if path.endswith(".md")]


def release_changes(root: Path, since_tag: str | None, fragments: list[Fragment]) -> tuple[list[Entry], Stats]:
    """Entries and statistics for the changes on the main line since the previous release tag.

    Every merge commit on the first-parent line is one Pull Request. Its entries are the fragments
    it added, or its title when it added none. Release Pull Requests are left out.
    """
    revision = f"{since_tag}..HEAD" if since_tag else "HEAD"
    by_path = {fragment.path.relative_to(root).as_posix(): fragment for fragment in fragments}
    used: set[str] = set()
    entries: list[Entry] = []
    pull_requests = 0

    log = git(root, "log", "--first-parent", "--reverse", "--format=%H%x1f%P%x1f%B%x1e", revision)
    for record in filter(str.strip, log.split("\x1e")):
        sha, parents_text, message = record.strip("\n").split("\x1f", 2)
        parents = parents_text.split()
        subject = message.strip().splitlines()[0] if message.strip() else ""
        if RELEASE_SUBJECT_RE.match(subject):
            continue
        if len(parents) > 1:
            pull_requests += 1
        match = PR_REF_RE.search(subject)
        ref = f"#{match[1]}" if match else None
        matched = [path for path in added_fragment_paths(root, sha, parents) if path in by_path and path not in used]
        if matched:
            for path in matched:
                used.add(path)
                fragment = by_path[path]
                entries.append(Entry(fragment.type, fragment.text, fragment.breaking, ref, sha))
        else:
            entries.append(replace(entry_from_title(message, ref), sha=sha))
    for path, fragment in by_path.items():  # fragments that no listed change added
        if path not in used:
            entries.append(Entry(fragment.type, fragment.text, fragment.breaking))

    dates = []
    for line in git(root, "log", "--no-merges", "--date=short", "--format=%ad%x1f%s", revision).splitlines():
        date, _, subject = line.partition("\x1f")
        if date and not RELEASE_SUBJECT_RE.match(subject):
            dates.append(date)
    stats = Stats(pull_requests, len(dates), min(dates, default=None), max(dates, default=None))
    return entries, stats


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def render_stats(stats: Stats) -> str:
    parts = [plural(stats.pull_requests, "pull request"), plural(stats.commits, "commit")]
    if stats.first and stats.last:
        days = (dt.date.fromisoformat(stats.last) - dt.date.fromisoformat(stats.first)).days + 1
        span = stats.first if stats.first == stats.last else f"{stats.first} → {stats.last}"
        parts.append(f"{plural(days, 'day')} ({span})")
    return "_" + " · ".join(parts) + "_"


def github_url(remote_url: str) -> str | None:
    """The web address of a GitHub remote (HTTPS or SSH); None for any other host."""
    match = GITHUB_REMOTE_RE.match(remote_url.strip())
    return f"https://github.com/{match[1]}" if match else None


def repository_url(root: Path, remote: str) -> str | None:
    """The GitHub web address of the remote, used for links in the changelog; None elsewhere."""
    return github_url(git(root, "remote", "get-url", remote, check=False))


def render_section(version: str, date: str, entries: list[Entry], stats: Stats, base_url: str | None = None) -> str:
    lines = [f"## [{version}] - {date}", "", render_stats(stats), ""]
    if not entries:
        lines += ["No changes recorded.", ""]
        return "\n".join(lines)
    by_type: dict[str, list[Entry]] = {}
    for entry in sorted(entries, key=lambda e: not e.breaking):  # stable: breaking first, then in order
        by_type.setdefault(entry.type, []).append(entry)
    for kind, title in SECTION_TITLES.items():
        if kind not in by_type:
            continue
        lines += [f"### {title}", ""]
        lines += [render_entry(entry, base_url) for entry in by_type[kind]]
        lines.append("")
    return "\n".join(lines)


def render_references(entry: Entry, base_url: str | None) -> str:
    """'(#12, 1a2b3c4)', as links to the Pull Request and the commit when the repository is on GitHub."""
    parts = []
    if entry.ref:
        number = entry.ref.lstrip("#")
        parts.append(f"[{entry.ref}]({base_url}/pull/{number})" if base_url else entry.ref)
    if entry.sha:
        short = entry.sha[:SHORT_SHA]
        parts.append(f"[{short}]({base_url}/commit/{entry.sha})" if base_url else short)
    return f" ({', '.join(parts)})" if parts else ""


def render_entry(entry: Entry, base_url: str | None = None) -> str:
    lines = entry.text.splitlines()
    lines[-1] += render_references(entry, base_url)
    prefix = "**Breaking:** " if entry.breaking else ""
    return "\n".join([f"- {prefix}{lines[0]}"] + [f"  {line}" if line.strip() else "" for line in lines[1:]])


def insert_section(changelog: str | None, section: str) -> str:
    """Insert a release section below [Unreleased], creating the changelog if needed."""
    text = (changelog if changelog is not None else CHANGELOG_HEADER).replace("\r\n", "\n")
    text = text.replace(LEGACY_CHANGELOG_INTRO, CHANGELOG_INTRO, 1)
    unreleased = UNRELEASED_RE.search(text)
    if unreleased:
        rest = text[unreleased.end():].lstrip("\n")
        if rest and not rest.startswith("## ["):
            raise DevError(
                "CHANGELOG.md has text under [Unreleased]; move it into fragments in "
                f"{FRAGMENTS_DIR.as_posix()}/ and leave the section empty"
            )
        return text[: unreleased.end()] + "\n" + section + ("\n" + rest if rest else "")
    first_release = re.search(r"^## \[", text, re.MULTILINE)
    if first_release:
        return text[: first_release.start()] + section + "\n" + text[first_release.start():]
    return text.rstrip("\n") + "\n\n" + section


def latest_section(changelog: str) -> tuple[str, str]:
    """Return the version and the text of the newest release section."""
    text = changelog.replace("\r\n", "\n")
    match = RELEASE_HEADING_RE.search(text)
    if not match:
        raise DevError("CHANGELOG.md has no release section '## [X.Y.Z] - YYYY-MM-DD'")
    following = re.search(r"^## \[", text[match.end():], re.MULTILINE)
    end = match.end() + following.start() if following else len(text)
    return match[1], text[match.start():end].strip() + "\n"


# --------------------------------------------------------------------------- version files


def replace_group(text: str, pattern: str, value: str, where: str) -> str:
    regex = re.compile(pattern, re.MULTILINE)
    if regex.groups < 1:
        raise DevError(f"{where}: pattern {pattern!r} has no group to replace")
    matches = list(regex.finditer(text))
    if len(matches) != 1:
        raise DevError(f"{where}: pattern {pattern!r} matched {len(matches)} times, expected exactly once")
    match = matches[0]
    return text[: match.start(1)] + value + text[match.end(1):]


def update_version_file(root: Path, entry: dict, version: str, date: str) -> Path:
    path = root / entry["path"]
    if not path.is_file():
        raise DevError(f"{entry['path']}: version file not found")
    with open(path, encoding="utf-8", newline="") as file:
        text = file.read()
    text = replace_group(text, entry["pattern"], version, entry["path"])
    if "date_pattern" in entry:
        text = replace_group(text, entry["date_pattern"], date, entry["path"])
    with open(path, "w", encoding="utf-8", newline="") as file:
        file.write(text)
    return path


# --------------------------------------------------------------------------- configuration


@dataclass
class Config:
    branch: str = "main"
    remote: str = "origin"
    major_tag: bool = False
    version_files: list[dict] = field(default_factory=list)


def load_config(root: Path) -> Config:
    path = root / CONFIG_PATH
    if not path.is_file():
        return Config()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise DevError(f"{CONFIG_PATH.as_posix()}: {error}") from error
    release = data.get("release", {})
    config = Config(
        branch=release.get("branch", "main"),
        remote=release.get("remote", "origin"),
        major_tag=release.get("major_tag", False),
        version_files=data.get("version_file", []),
    )
    for index, entry in enumerate(config.version_files):
        for key in ("path", "pattern"):
            if not isinstance(entry.get(key), str):
                raise DevError(f"{CONFIG_PATH.as_posix()}: version_file #{index + 1} needs a string '{key}'")
        for key in ("pattern", "date_pattern"):
            if key in entry:
                try:
                    re.compile(entry[key])
                except re.error as error:
                    raise DevError(f"{CONFIG_PATH.as_posix()}: invalid {key} in {entry['path']}: {error}") from error
    return config


# --------------------------------------------------------------------------- git


def git(root: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if check and result.returncode != 0:
        raise DevError(f"git {' '.join(args)} failed:\n{result.stderr.strip()}")
    return result.stdout


def repo_root(start: Path) -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=start, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise DevError(f"{start} is not inside a git repository")
    return Path(result.stdout.strip())


def latest_tag(root: Path) -> tuple[str | None, Version]:
    """The highest vX.Y.Z tag reachable from HEAD, and its version (0.0.0 if none)."""
    tags = [
        (parse_version(match[1]), name)
        for name in git(root, "tag", "--list", "v*", "--merged", "HEAD").split()
        if (match := TAG_RE.match(name))
    ]
    if not tags:
        return None, (0, 0, 0)
    version, name = max(tags)
    return name, version


def commit_messages(root: Path, since_tag: str | None) -> list[str]:
    revision = f"{since_tag}..HEAD" if since_tag else "HEAD"
    output = git(root, "log", "--format=%B%x00", revision)
    return [message.strip() for message in output.split("\x00") if message.strip()]


def tag_exists(root: Path, tag: str) -> bool:
    return bool(git(root, "tag", "--list", tag).strip())


def preflight(root: Path, config: Config, fetch: bool) -> list[str]:
    """Problems that block a release: wrong branch, unclean tree, out of sync with the remote."""
    problems = []
    branch = git(root, "branch", "--show-current").strip()
    if branch != config.branch:
        problems.append(f"current branch is {branch or '(detached HEAD)'!r}, expected {config.branch!r}")
    if git(root, "status", "--porcelain").strip():
        problems.append("the working tree is not clean; commit or stash your changes")
    submodules = git(root, "submodule", "status", "--recursive")
    if any(line[:1] in "-+U" for line in submodules.splitlines()):
        problems.append("submodules are not initialized or not at the recorded commit")
    upstream = f"{config.remote}/{config.branch}"
    if fetch:
        git(root, "fetch", "--quiet", config.remote, config.branch)
    remote_head = git(root, "rev-parse", "--verify", "--quiet", upstream, check=False).strip()
    if not remote_head:
        problems.append(f"{upstream} not found; push {config.branch} first")
    elif remote_head != git(root, "rev-parse", "HEAD").strip():
        problems.append(f"{config.branch} is not in sync with {upstream}; pull or push first")
    return problems


# --------------------------------------------------------------------------- commands


def branch_problems(branch: str, config: Config) -> list[str]:
    if branch == config.branch:
        return [f"you are on {config.branch!r}; create a branch '<type>/<short-description>' first"]
    if not BRANCH_RE.match(branch):
        return [f"branch {branch!r}: expected '<type>/<short-description>' in kebab-case, "
                f"type one of {', '.join(COMMIT_TYPES)}"]
    return []


def cmd_check(root: Path, args: argparse.Namespace) -> int:
    config = load_config(root)
    branch = args.branch or git(root, "branch", "--show-current").strip()
    if not branch:
        raise DevError("detached HEAD; check out a branch or pass --branch")
    problems = branch_problems(branch, config)
    if branch == config.branch:
        raise DevError(problems[0])

    upstream = f"{config.remote}/{config.branch}"
    base_ref = args.base or (upstream if git(root, "rev-parse", "--verify", "--quiet", upstream, check=False).strip()
                             else config.branch)
    base = git(root, "merge-base", base_ref, "HEAD").strip()

    commits = git(root, "log", "--reverse", "--format=%h%x1f%p%x1f%B%x1e", f"{base}..HEAD").split("\x1e")
    count = 0
    for record in filter(str.strip, commits):
        short, parents, message = record.strip("\n").split("\x1f", 2)
        count += 1
        subject = message.strip().splitlines()[0] if message.strip() else ""
        if len(parents.split()) > 1:
            problems.append(f"{short} is a merge commit; update the branch with 'git rebase {base_ref}' instead")
        elif subject.startswith(FIXUP_PREFIXES):
            problems.append(f"{short} {subject!r}: fold it into its commit with 'git rebase -i --autosquash {base_ref}'")
        else:
            problems += [f"{short} {problem}" for problem in commit_problems(message)]

    added = git(root, "diff", "--name-only", "--diff-filter=A", base, "HEAD", "--", FRAGMENTS_DIR.as_posix()).split()
    added_fragments = [path for path in added if path.endswith(".md")]
    match = BRANCH_RE.match(branch)
    if match and match["type"] in FRAGMENT_REQUIRED and not added_fragments:
        problems.append(f"a {match['type']} branch needs a changelog fragment in {FRAGMENTS_DIR.as_posix()}/, "
                        f"e.g. {FRAGMENTS_DIR.as_posix()}/{branch.replace('/', '-')}.md")
    try:
        load_fragments(root)
    except DevError as error:
        problems.append(str(error))

    print(f"Branch:    {branch}")
    print(f"Base:      {base_ref} ({base[:7]})")
    print(f"Commits:   {count}")
    print(f"Fragments: {', '.join(added_fragments) or 'none added'}")
    if problems:
        print("\nProblems:")
        print("\n".join(f"  - {problem}" for problem in problems))
        return 1
    print("\nOK")
    return 0


def cmd_commit_msg(root: Path, args: argparse.Namespace) -> int:
    message = clean_message(Path(args.file).read_text(encoding="utf-8", errors="replace"))
    subject = message.splitlines()[0] if message else ""
    if not message or subject.startswith(("Merge ", *FIXUP_PREFIXES)):
        return 0  # empty messages are refused by git itself; merges and fix-ups are checked by 'check'
    problems = commit_problems(message)
    if not problems:
        return 0
    print("commit message rejected by dev-workflow:", file=sys.stderr)
    print("\n".join(f"  - {problem}" for problem in problems), file=sys.stderr)
    print("Example: 'feat(io): load the house layout from JSON'. See docs/workflow.md.", file=sys.stderr)
    return 1


def hook_script() -> str:
    python = Path(sys.executable).as_posix()
    script = Path(__file__).resolve().as_posix()
    return (
        "#!/bin/sh\n"
        f"{HOOK_MARKER} (dev.py install-hook): validate the commit message format.\n"
        f'exec "{python}" "{script}" commit-msg "$1"\n'
    )


def cmd_install_hook(root: Path, args: argparse.Namespace) -> int:
    hooks = Path(git(root, "rev-parse", "--git-path", "hooks").strip())
    path = hooks if hooks.is_absolute() else root / hooks
    path = path / "commit-msg"
    content = hook_script()
    if path.is_file():
        existing = path.read_text(encoding="utf-8", errors="replace")
        if existing == content:
            print(f"{path} is already installed.")
            return 0
        if HOOK_MARKER not in existing and not args.force:
            raise DevError(f"{path} exists and was not installed by dev-workflow; use --force to replace it")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write(content)
    path.chmod(0o755)
    print(f"Installed {path}")
    return 0


def cmd_release(root: Path, args: argparse.Namespace) -> int:
    config = load_config(root)
    problems = preflight(root, config, fetch=not args.no_fetch)
    if problems and not args.dry_run:
        raise DevError("cannot release:\n" + "\n".join(f"  - {problem}" for problem in problems))

    previous_tag, current = latest_tag(root)
    messages = commit_messages(root, previous_tag)
    fragments = load_fragments(root)

    if args.version:
        new = parse_version(args.version)
        if new <= current:
            raise DevError(f"version {args.version} is not newer than {format_version(current)}")
        reason = "set by --version"
    else:
        bump = compute_bump(messages, fragments)
        if bump == NONE:
            since = previous_tag or "the first commit"
            raise DevError(f"nothing to release: no feat, fix, perf, refactor or breaking change since {since}")
        new = next_version(current, bump)
        reason = f"{BUMP_NAMES[bump]} bump"

    version = format_version(new)
    tag = f"v{version}"
    if tag_exists(root, tag):
        raise DevError(f"tag {tag} already exists")
    date = args.date or dt.date.today().isoformat()
    branch = f"chore/release-{tag}"
    entries, stats = release_changes(root, previous_tag, fragments)
    section = render_section(version, date, entries, stats, repository_url(root, config.remote))

    print(f"Previous release: {previous_tag or 'none'}")
    print(f"Next release:     {tag} ({reason}, {plural(stats.pull_requests, 'pull request')}, "
          f"{plural(stats.commits, 'commit')}, {plural(len(fragments), 'fragment')})")
    print(f"Release branch:   {branch}")
    print(f"Version files:    {', '.join(entry['path'] for entry in config.version_files) or 'none'}")
    print()
    print(section)

    if args.dry_run:
        if problems:
            print("A real release would stop here:")
            print("\n".join(f"  - {problem}" for problem in problems))
        print("Dry run: nothing changed.")
        return 0

    git(root, "switch", "--quiet", "--create", branch)
    changed = [update_version_file(root, entry, version, date) for entry in config.version_files]
    changelog_path = root / CHANGELOG_PATH
    existing = changelog_path.read_text(encoding="utf-8") if changelog_path.is_file() else None
    with open(changelog_path, "w", encoding="utf-8", newline="\n") as file:
        file.write(insert_section(existing, section))
    changed.append(changelog_path)
    git(root, "add", "--", *(str(path.relative_to(root)) for path in changed))
    if fragments:
        git(root, "rm", "--quiet", "--", *(str(f.path.relative_to(root)) for f in fragments))
    git(root, "commit", "--quiet", "-m", f"chore(release): {tag}")

    print(f"Created branch {branch} with commit 'chore(release): {tag}'.")
    print("Next steps:")
    print(f"  git push -u {config.remote} {branch}")
    print(f"  open a Pull Request titled 'chore(release): {tag}' and merge it")
    print(f"  git switch {config.branch} && git pull")
    print(f"  python {Path(__file__).as_posix()} tag")
    return 0


def cmd_tag(root: Path, args: argparse.Namespace) -> int:
    config = load_config(root)
    problems = preflight(root, config, fetch=not args.no_fetch)
    if problems:
        raise DevError("cannot tag:\n" + "\n".join(f"  - {problem}" for problem in problems))

    changelog_path = root / CHANGELOG_PATH
    if not changelog_path.is_file():
        raise DevError("CHANGELOG.md not found; run 'release' first")
    version, notes = latest_section(changelog_path.read_text(encoding="utf-8"))
    tag = f"v{version}"
    if tag_exists(root, tag):
        raise DevError(f"tag {tag} already exists; the newest changelog section is already released")
    previous_tag, current = latest_tag(root)
    if parse_version(version) <= current:
        raise DevError(f"CHANGELOG.md version {version} is not newer than {previous_tag}")

    release_title = f"chore(release): {tag}"
    revision = f"{previous_tag}..HEAD" if previous_tag else "HEAD"
    release_commit = None
    for line in git(root, "log", "--no-merges", "--format=%H %s", revision).splitlines():
        sha, _, subject = line.partition(" ")
        if subject.startswith(release_title):
            release_commit = sha
            break
    if release_commit is None:
        raise DevError(f"no commit '{release_title}' on {config.branch}; merge the release Pull Request first")
    # HEAD must be the release commit itself, or the merge commit that brought it in.
    head = git(root, "rev-parse", "HEAD").strip()
    after = git(root, "rev-list", f"{release_commit}..HEAD").split()
    head_parents = git(root, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
    if after and not (after == [head] and release_commit in head_parents):
        raise DevError(
            f"{config.branch} has commits after the release; "
            "they would be tagged without a changelog entry"
        )

    git(root, "tag", "--annotate", "--cleanup=whitespace", "-m", f"{tag}\n\n{notes}", tag)
    print(f"Created annotated tag {tag} on {git(root, 'rev-parse', '--short', 'HEAD').strip()}.")
    print("Next steps:")
    print(f"  git push {config.remote} {tag}")
    if config.major_tag and parse_version(version)[0] >= 1:
        major = f"v{parse_version(version)[0]}"
        print(f"  git tag -f -a {major} -m \"{major} -> {tag}\" {tag}")
        print(f"  git push -f {config.remote} {major}")
    return 0


# --------------------------------------------------------------------------- entry point


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dev.py", description="dev-workflow release tooling")
    parser.add_argument("-C", dest="directory", default=".", help="run in this repository (default: .)")
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="validate the current branch before a Pull Request")
    check.add_argument("--base", help="compare with this ref (default: origin/main, or main)")
    check.add_argument("--branch", help="branch name to validate (default: the current branch)")
    check.set_defaults(handler=cmd_check)

    commit_msg = commands.add_parser("commit-msg", help="validate a commit message file")
    commit_msg.add_argument("file", help="the file git passes to the commit-msg hook")
    commit_msg.set_defaults(handler=cmd_commit_msg)

    install_hook = commands.add_parser("install-hook", help="install the commit-msg hook")
    install_hook.add_argument("--force", action="store_true", help="replace a commit-msg hook not made by dev-workflow")
    install_hook.set_defaults(handler=cmd_install_hook)

    release =commands.add_parser("release", help="prepare a release branch")
    release.add_argument("--version", help="release this version instead of computing it")
    release.add_argument("--dry-run", action="store_true", help="show the release without changing anything")
    release.add_argument("--date", help="release date, YYYY-MM-DD (default: today)")
    release.add_argument("--no-fetch", action="store_true", help="do not fetch the remote before checking")
    release.set_defaults(handler=cmd_release)

    tag = commands.add_parser("tag", help="tag the merged release on main")
    tag.add_argument("--no-fetch", action="store_true", help="do not fetch the remote before checking")
    tag.set_defaults(handler=cmd_tag)
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        date = getattr(args, "date", None)
        if date:
            try:
                dt.date.fromisoformat(date)
            except ValueError as error:
                raise DevError(f"invalid --date {date!r}, expected YYYY-MM-DD") from error
        root = repo_root(Path(args.directory))
        return args.handler(root, args)
    except DevError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
