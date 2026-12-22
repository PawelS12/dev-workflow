"""Tests of tools/dev.py. Run: python -m unittest discover -s tests"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import dev  # noqa: E402


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8", newline="\n")
    return path


def without_hashes(text: str) -> str:
    """Replace short commit hashes in changelog references with SHA, for comparisons."""
    return re.sub(r"(\(|, )[0-9a-f]{7}\)", r"\1SHA)", text)


def fragment(directory: Path, name: str, kind: str, text: str, breaking: bool = False) -> Path:
    meta = f"type: {kind}\n" + ("breaking: true\n" if breaking else "")
    return write(directory / f"{name}.md", f"---\n{meta}---\n{text}\n")


class VersionTest(unittest.TestCase):
    def test_parse_and_format(self):
        self.assertEqual(dev.parse_version("1.20.3"), (1, 20, 3))
        self.assertEqual(dev.format_version((1, 20, 3)), "1.20.3")
        for bad in ("1.2", "v1.2.3", "1.2.3-rc1", ""):
            with self.assertRaises(dev.DevError):
                dev.parse_version(bad)

    def test_next_version(self):
        self.assertEqual(dev.next_version((1, 2, 3), dev.PATCH), (1, 2, 4))
        self.assertEqual(dev.next_version((1, 2, 3), dev.MINOR), (1, 3, 0))
        self.assertEqual(dev.next_version((1, 2, 3), dev.MAJOR), (2, 0, 0))
        self.assertEqual(dev.next_version((1, 2, 3), dev.NONE), (1, 2, 3))

    def test_breaking_change_bumps_minor_in_0x(self):
        self.assertEqual(dev.next_version((0, 4, 1), dev.MAJOR), (0, 5, 0))
        self.assertEqual(dev.next_version((0, 0, 0), dev.MINOR), (0, 1, 0))


class CommitTest(unittest.TestCase):
    def test_conventional_commit(self):
        commit = dev.parse_commit("feat(pub): load layout from JSON\n\nBecause.")
        self.assertEqual((commit.type, commit.scope, commit.description), ("feat", "pub", "load layout from JSON"))
        self.assertFalse(commit.breaking)

    def test_breaking_markers(self):
        self.assertTrue(dev.parse_commit("feat!: drop the old API").breaking)
        self.assertTrue(dev.parse_commit("fix(io)!: change the file format").breaking)
        self.assertTrue(dev.parse_commit("fix: x\n\nBREAKING CHANGE: config moved").breaking)
        self.assertTrue(dev.parse_commit("fix: x\n\nBREAKING-CHANGE: config moved").breaking)
        self.assertFalse(dev.parse_commit("fix: x\n\nnot a BREAKING CHANGE: footer").breaking)

    def test_merge_commit_titled_after_pr(self):
        self.assertEqual(dev.parse_commit("feat: add login (#12)\n\nPR body").type, "feat")

    def test_non_conventional(self):
        for message in ("Merge pull request #3 from x/y", "Fix bug", "feat:missing space", "Feat: upper", ""):
            self.assertIsNone(dev.parse_commit(message), message)

    def test_commit_problems_valid(self):
        for message in ("feat: add login", "fix(io)!: change the format\n\nBREAKING CHANGE: x",
                        "chore(release): v1.2.0 (#5)", "docs: explain the API\n\nWhy it matters."):
            self.assertEqual(dev.commit_problems(message), [], message)

    def test_commit_problems_invalid(self):
        cases = {
            "Add login": "expected '<type>",
            "feature: add login": "unknown type 'feature'",
            "feat: Add login": "lowercase",
            "feat: add login.": "no period",
            "feat: " + "x" * 70: "at most 72",
            "feat: add login\nmore text": "second line empty",
        }
        for message, expected in cases.items():
            problems = dev.commit_problems(message)
            self.assertTrue(any(expected in problem for problem in problems), (message, problems))

    def test_clean_message(self):
        raw = "feat: add x\n\nBody.\n# Please enter the commit message\n" \
              "# ------------------------ >8 ------------------------\ndiff --git a/x b/x\n"
        self.assertEqual(dev.clean_message(raw), "feat: add x\n\nBody.")

    def test_branch_names(self):
        config = dev.Config()
        for name in ("feat/json-layout", "fix/pub-data-race", "chore/release-v0.1.0", "ci/reusable-workflows"):
            self.assertEqual(dev.branch_problems(name, config), [], name)
        for name in ("main", "feature/x", "feat/Json", "feat/json_layout", "feat/", "json-layout", "feat/a/b"):
            self.assertNotEqual(dev.branch_problems(name, config), [], name)

    def test_compute_bump(self):
        self.assertEqual(dev.compute_bump(["docs: a", "chore: b", "Initial commit"], []), dev.NONE)
        self.assertEqual(dev.compute_bump(["fix: a", "docs: b"], []), dev.PATCH)
        self.assertEqual(dev.compute_bump(["refactor: a"], []), dev.PATCH)
        self.assertEqual(dev.compute_bump(["fix: a", "feat: b"], []), dev.MINOR)
        self.assertEqual(dev.compute_bump(["feat: a", "chore!: b"], []), dev.MAJOR)


class FragmentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse(self):
        path = fragment(self.dir, "feat-x", "feat", "Line one.\nLine two.", breaking=True)
        parsed = dev.parse_fragment(path)
        self.assertEqual((parsed.type, parsed.breaking, parsed.text), ("feat", True, "Line one.\nLine two."))

    def test_crlf(self):
        path = self.dir / "fix-x.md"
        path.write_bytes(b"---\r\ntype: fix\r\n---\r\nFixed.\r\n")
        self.assertEqual(dev.parse_fragment(path).text, "Fixed.")

    def test_invalid(self):
        cases = {
            "no-front-matter": "Just text\n",
            "bad-type": "---\ntype: docz\n---\nText\n",
            "no-type": "---\nbreaking: true\n---\nText\n",
            "bad-breaking": "---\ntype: fix\nbreaking: yes\n---\nText\n",
            "unknown-key": "---\ntype: fix\nscope: io\n---\nText\n",
            "empty": "---\ntype: fix\n---\n\n",
        }
        for name, content in cases.items():
            path = write(self.dir / f"{name}.md", content)
            with self.assertRaises(dev.DevError, msg=name):
                dev.parse_fragment(path)

    def test_fragments_bump(self):
        feat = dev.parse_fragment(fragment(self.dir, "a", "feat", "New."))
        breaking = dev.parse_fragment(fragment(self.dir, "b", "fix", "Changed.", breaking=True))
        self.assertEqual(dev.compute_bump(["docs: x"], [feat]), dev.MINOR)
        self.assertEqual(dev.compute_bump([], [breaking]), dev.MAJOR)

    def test_load_ignores_other_files(self):
        fragment(self.dir / dev.FRAGMENTS_DIR, "fix-a", "fix", "A.")
        (self.dir / dev.FRAGMENTS_DIR / ".gitkeep").touch()
        self.assertEqual([f.path.name for f in dev.load_fragments(self.dir)], ["fix-a.md"])
        self.assertEqual(dev.load_fragments(self.dir / "missing"), [])


class ChangelogTest(unittest.TestCase):
    STATS = dev.Stats(pull_requests=4, commits=9, first="2026-12-13", last="2026-12-15")

    def test_render_section(self):
        entries = [
            dev.Entry("fix", "Fixed B.", ref="#2", sha="b" * 40),
            dev.Entry("docs", "explain the setup", ref="#3", sha="c" * 40),
            dev.Entry("feat", "Added A.\nMore about A.", ref="#1", sha="a" * 40),
            dev.Entry("feat", "Removed the old API.", breaking=True, ref="#4", sha="d" * 40),
            dev.Entry("chore", "**deps:** update the toolchain", sha="e" * 40),
            dev.Entry(dev.OTHER, "Initial import"),
        ]
        expected = textwrap.dedent("""\
            ## [1.2.0] - 2026-12-15

            _4 pull requests · 9 commits · 3 days (2026-12-13 → 2026-12-15)_

            ### Features (feat)

            - **Breaking:** Removed the old API. (#4, ddddddd)
            - Added A.
              More about A. (#1, aaaaaaa)

            ### Fixes (fix)

            - Fixed B. (#2, bbbbbbb)

            ### Documentation (docs)

            - explain the setup (#3, ccccccc)

            ### Chores (chore)

            - **deps:** update the toolchain (eeeeeee)

            ### Other changes

            - Initial import
            """)
        self.assertEqual(dev.render_section("1.2.0", "2026-12-15", entries, self.STATS), expected)

    def test_render_links_on_github(self):
        base = "https://github.com/owner/repo"
        entry = dev.Entry("feat", "Add A.", ref="#12", sha="1a2b3c4" + "0" * 33)
        self.assertEqual(dev.render_entry(entry, base),
                         f"- Add A. ([#12]({base}/pull/12), [1a2b3c4]({base}/commit/1a2b3c4{'0' * 33}))")
        self.assertEqual(dev.render_entry(dev.Entry("chore", "initial commit", sha="f" * 40), base),
                         f"- initial commit ([fffffff]({base}/commit/{'f' * 40}))")
        self.assertEqual(dev.render_entry(dev.Entry("feat", "From a fragment.")), "- From a fragment.")

    def test_github_url(self):
        for remote in ("https://github.com/owner/repo.git", "https://github.com/owner/repo",
                       "git@github.com:owner/repo.git", "ssh://git@github.com/owner/repo.git"):
            self.assertEqual(dev.github_url(remote), "https://github.com/owner/repo", remote)
        for remote in ("https://gitlab.com/owner/repo.git", "C:/repos/origin.git", ""):
            self.assertIsNone(dev.github_url(remote), remote)

    def test_render_without_changes(self):
        self.assertEqual(dev.render_section("0.1.1", "2026-12-15", [], dev.Stats(0, 0, None, None)),
                         "## [0.1.1] - 2026-12-15\n\n_0 pull requests · 0 commits_\n\nNo changes recorded.\n")

    def test_render_stats(self):
        self.assertEqual(dev.render_stats(dev.Stats(1, 1, "2026-12-15", "2026-12-15")),
                         "_1 pull request · 1 commit · 1 day (2026-12-15)_")
        self.assertEqual(dev.render_stats(dev.Stats(2, 5, "2026-11-30", "2026-12-01")),
                         "_2 pull requests · 5 commits · 2 days (2026-11-30 → 2026-12-01)_")
        self.assertEqual(dev.render_stats(dev.Stats(3, 7, "2026-12-15", "2026-12-15"), "Since the start"),
                         "_Since the start: 3 pull requests · 7 commits · 1 day (2026-12-15)_")

    def test_render_series(self):
        section = dev.render_section("1.0.0", "2026-12-20", [], dev.Stats(1, 2, None, None),
                                     series=("Since the start", dev.Stats(16, 33, None, None)))
        self.assertTrue(section.startswith("## [1.0.0] - 2026-12-20\n\n_1 pull request · 2 commits_\n\n"
                                           "_Since the start: 16 pull requests · 33 commits_\n\n"))

    def test_entry_from_title(self):
        self.assertEqual(dev.entry_from_title("feat(io): load the layout (#12)\n\nPR body", "#12"),
                         dev.Entry("feat", "**io:** load the layout", False, "#12"))
        self.assertEqual(dev.entry_from_title("fix!: change the format", None),
                         dev.Entry("fix", "change the format", True, None))
        self.assertEqual(dev.entry_from_title("Merge pull request #7 from x/feat/y", None),
                         dev.Entry(dev.OTHER, "Merge pull request #7 from x/feat/y", False, None))
        self.assertEqual(dev.entry_from_title("style: reformat", None).type, dev.OTHER)

    def test_legacy_intro_is_replaced(self):
        legacy = f"# Changelog\n\n{dev.LEGACY_CHANGELOG_INTRO}\n## [Unreleased]\n\n## [0.1.0] - 2026-12-01\n\nOld.\n"
        text = dev.insert_section(legacy, "## [0.2.0] - 2026-12-15\n\nNew.\n")
        self.assertTrue(text.startswith(dev.CHANGELOG_HEADER))
        self.assertNotIn("Keep a Changelog", text)

    def test_insert_into_new_changelog(self):
        text = dev.insert_section(None, "## [0.1.0] - 2026-12-15\n\nInternal changes only.\n")
        self.assertTrue(text.startswith("# Changelog\n"))
        self.assertIn("## [Unreleased]\n\n## [0.1.0] - 2026-12-15\n\nInternal changes only.\n", text)
        self.assertTrue(text.endswith("only.\n"))

    def test_insert_above_previous_release(self):
        old = dev.insert_section(None, "## [0.1.0] - 2026-12-01\n\nOld.\n")
        text = dev.insert_section(old, "## [0.2.0] - 2026-12-15\n\nNew.\n")
        self.assertIn("## [Unreleased]\n\n## [0.2.0] - 2026-12-15\n\nNew.\n\n## [0.1.0] - 2026-12-01\n\nOld.\n", text)
        self.assertEqual(dev.latest_section(text), ("0.2.0", "## [0.2.0] - 2026-12-15\n\nNew.\n"))

    def test_insert_without_unreleased_heading(self):
        text = dev.insert_section("# Changelog\n\n## [0.1.0] - 2026-12-01\n\nOld.\n", "## [0.2.0] - 2026-12-15\n\nNew.\n")
        self.assertIn("# Changelog\n\n## [0.2.0] - 2026-12-15\n\nNew.\n\n## [0.1.0]", text)

    def test_text_under_unreleased_is_refused(self):
        with self.assertRaises(dev.DevError):
            dev.insert_section("# Changelog\n\n## [Unreleased]\n\n- hand-written\n", "## [0.1.0] - 2026-12-15\n")

    def test_latest_section_missing(self):
        with self.assertRaises(dev.DevError):
            dev.latest_section(dev.CHANGELOG_HEADER)


class VersionFileTest(unittest.TestCase):
    def test_replace_group(self):
        text = "project(demo VERSION 0.1.0 LANGUAGES CXX)\n"
        pattern = r"project\(\s*\w+\s+VERSION\s+(\d+\.\d+\.\d+)"
        self.assertEqual(dev.replace_group(text, pattern, "0.2.0", "CMakeLists.txt"),
                         "project(demo VERSION 0.2.0 LANGUAGES CXX)\n")

    def test_replace_group_errors(self):
        with self.assertRaises(dev.DevError):
            dev.replace_group("version = 1.0.0", r"version = \d", "2", "x")  # no group
        with self.assertRaises(dev.DevError):
            dev.replace_group("nothing", r"version = (\S+)", "2", "x")  # no match
        with self.assertRaises(dev.DevError):
            dev.replace_group("version = 1\nversion = 2\n", r"^version = (\S+)", "3", "x")  # two matches

    def test_update_keeps_line_endings_and_sets_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_bytes(b"# Demo\r\n\r\n> **Version:** 0.1.0 (2026-01-01)\r\n")
            entry = {
                "path": "README.md",
                "pattern": r"\*\*Version:\*\* (\d+\.\d+\.\d+)",
                "date_pattern": r"\*\*Version:\*\* \d+\.\d+\.\d+ \((\d{4}-\d{2}-\d{2})\)",
            }
            dev.update_version_file(root, entry, "0.2.0", "2026-12-15")
            self.assertEqual((root / "README.md").read_bytes(), b"# Demo\r\n\r\n> **Version:** 0.2.0 (2026-12-15)\r\n")


class ConfigTest(unittest.TestCase):
    def test_defaults_without_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = dev.load_config(Path(tmp))
        self.assertEqual((config.branch, config.remote, config.major_tag, config.version_files),
                         ("main", "origin", False, []))

    def test_invalid(self):
        for content in ('[[version_file]]\npath = "x"\n', '[[version_file]]\npath = "x"\npattern = "("\n', "not toml ="):
            with tempfile.TemporaryDirectory() as tmp:
                write(Path(tmp) / dev.CONFIG_PATH, content)
                with self.assertRaises(dev.DevError, msg=content):
                    dev.load_config(Path(tmp))


class GitRepoTest(unittest.TestCase):
    """End-to-end tests on a real repository with a local bare 'origin'."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.origin = base / "origin.git"
        self.repo = base / "work"
        self.run_git(base, "init", "--quiet", "--bare", "--initial-branch=main", str(self.origin))
        self.run_git(base, "init", "--quiet", "--initial-branch=main", str(self.repo))
        for key, value in (("user.name", "Test"), ("user.email", "test@example.invalid"),
                           ("commit.gpgsign", "false"), ("tag.gpgsign", "false"), ("core.autocrlf", "false")):
            self.git("config", key, value)
        self.git("remote", "add", "origin", str(self.origin))
        write(self.repo / "CMakeLists.txt", "project(demo VERSION 0.0.0 LANGUAGES CXX)\n")
        write(self.repo / "README.md", "# Demo\n\n> **Version:** 0.0.0 (2000-01-01) · [Changelog](CHANGELOG.md)\n")
        write(self.repo / dev.CONFIG_PATH, r"""
            [[version_file]]
            path = "CMakeLists.txt"
            pattern = 'project\(\s*\w+\s+VERSION\s+(\d+\.\d+\.\d+)'

            [[version_file]]
            path = "README.md"
            pattern = '\*\*Version:\*\* (\d+\.\d+\.\d+)'
            date_pattern = '\*\*Version:\*\* \d+\.\d+\.\d+ \((\d{4}-\d{2}-\d{2})\)'
            """)
        self.commit_all("Initial import")  # not a conventional commit: ignored
        self.git("push", "--quiet", "-u", "origin", "main")

    def tearDown(self):
        self.tmp.cleanup()

    # helpers

    @staticmethod
    def run_git(cwd: Path, *args: str, date: str | None = None) -> str:
        env = None
        if date:  # fixed author and committer dates, e.g. "2026-12-01T10:00:00"
            env = {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=env).stdout

    def git(self, *args: str, date: str | None = None) -> str:
        return self.run_git(self.repo, *args, date=date)

    def commit_all(self, message: str, date: str | None = None) -> None:
        self.git("add", "--all")
        self.git("commit", "--quiet", "--allow-empty", "-m", message, date=date)

    def feature(self, branch: str, kind: str, text: str, pr: int, date: str | None = None) -> None:
        """Simulate a merged Pull Request: branch, commit with fragment, merge commit, push."""
        self.git("switch", "--quiet", "-c", branch)
        fragment(self.repo / dev.FRAGMENTS_DIR, branch.replace("/", "-"), kind, text)
        self.commit_all(f"{branch.split('/')[0]}: {text.lower().rstrip('.')}", date=date)
        self.merge(branch, f"{kind}: {text.lower().rstrip('.')} (#{pr})")

    def pull_request(self, branch: str, title: str, commits: list[tuple[str, str]]) -> None:
        """Simulate a merged Pull Request without a fragment: (message, date) commits, merge commit."""
        self.git("switch", "--quiet", "-c", branch)
        for message, date in commits:
            self.commit_all(message, date=date)
        self.merge(branch, title)

    def merge(self, branch: str, title: str) -> None:
        self.git("switch", "--quiet", "main")
        self.git("merge", "--quiet", "--no-ff", "-m", title, branch)
        self.git("branch", "--quiet", "-D", branch)
        self.git("push", "--quiet", "origin", "main")

    def dev(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = dev.main(["-C", str(self.repo), *args])
        return code, out.getvalue(), err.getvalue()

    def release_and_merge(self, version: str, date: str, pr: int) -> None:
        code, out, err = self.dev("release", "--no-fetch", "--date", date)
        self.assertEqual(code, 0, err)
        self.merge(f"chore/release-v{version}", f"chore(release): v{version} (#{pr})")

    # tests

    def test_full_release_cycle(self):
        self.feature("feat/json-layout", "feat", "Load the layout from JSON.", 1)
        self.feature("fix/crash", "fix", "Fix a crash on empty input.", 2)

        code, out, err = self.dev("release", "--dry-run", "--no-fetch", "--date", "2026-12-15")
        self.assertEqual(code, 0, err)
        self.assertIn("Next release:     v0.1.0 (minor bump", out)
        self.assertIn("- Load the layout from JSON.", out)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.git("branch", "--show-current").strip(), "main")

        code, out, err = self.dev("release", "--no-fetch", "--date", "2026-12-15")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.git("branch", "--show-current").strip(), "chore/release-v0.1.0")
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), "chore(release): v0.1.0")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertIn("VERSION 0.1.0 LANGUAGES", (self.repo / "CMakeLists.txt").read_text())
        self.assertIn("**Version:** 0.1.0 (2026-12-15)", (self.repo / "README.md").read_text(encoding="utf-8"))
        changelog = (self.repo / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("### Features (feat)\n\n- Load the layout from JSON. (#1, SHA)\n\n"
                      "### Fixes (fix)\n\n- Fix a crash on empty input. (#2, SHA)\n\n"
                      "### Other changes\n\n- Initial import (SHA)\n", without_hashes(changelog))
        merge = self.git("log", "--merges", "--format=%h", "--abbrev=7", "--grep=#1)").strip()
        self.assertIn(f"(#1, {merge})", changelog)
        self.assertRegex(changelog, r"## \[0\.1\.0\] - 2026-12-15\n\n_2 pull requests · 3 commits · 1 day \(\d{4}-\d\d-\d\d\)_\n")
        self.assertEqual(list((self.repo / dev.FRAGMENTS_DIR).glob("*.md")), [])

        # tag refuses before the release PR is merged
        self.git("switch", "--quiet", "main")
        code, _, err = self.dev("tag", "--no-fetch")
        self.assertEqual(code, 1)

        self.merge("chore/release-v0.1.0", "chore(release): v0.1.0 (#3)")
        code, out, err = self.dev("tag", "--no-fetch")
        self.assertEqual(code, 0, err)
        self.assertIn("git push origin v0.1.0", out)
        self.assertEqual(self.git("cat-file", "-t", "v0.1.0").strip(), "tag")  # annotated
        message = self.git("tag", "-l", "--format=%(contents)", "v0.1.0")
        self.assertIn("### Features (feat)", message)  # markdown headings survive in the tag message
        self.assertEqual(self.git("rev-parse", "v0.1.0^{commit}"), self.git("rev-parse", "HEAD"))

        # a second tag run refuses
        code, _, err = self.dev("tag", "--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)

        # next release starts from v0.1.0 and stacks above the previous section
        self.feature("fix/typo", "fix", "Fix the help text.", 4)
        self.release_and_merge("0.1.1", "2026-12-20", 5)
        changelog = (self.repo / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertLess(changelog.index("## [0.1.1]"), changelog.index("## [0.1.0]"))

    def test_nothing_to_release(self):
        self.commit_all("docs: update readme")
        self.git("push", "--quiet")
        code, _, err = self.dev("release", "--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("nothing to release", err)

    def test_explicit_version(self):
        self.commit_all("docs: update readme")
        self.git("push", "--quiet")
        code, out, err = self.dev("release", "--no-fetch", "--dry-run", "--version", "1.0.0")
        self.assertEqual(code, 0, err)
        self.assertIn("v1.0.0 (set by --version", out)
        self.assertIn("### Documentation (docs)\n\n- update readme (SHA)\n", without_hashes(out))

    def test_changelog_lists_every_pull_request(self):
        self.commit_all("chore: before the release", date="2026-11-01T09:00:00")
        self.git("push", "--quiet")
        code, _, err = self.dev("release", "--no-fetch", "--version", "0.1.0", "--date", "2026-11-01")
        self.assertEqual(code, 0, err)
        self.merge("chore/release-v0.1.0", "chore(release): v0.1.0 (#1)")
        self.assertEqual(self.dev("tag", "--no-fetch")[0], 0)

        self.pull_request("docs/setup", "docs: explain the setup (#2)",
                          [("docs: explain the setup", "2026-12-01T10:00:00")])
        self.feature("feat/json-layout", "feat", "Load the layout from JSON.", 3, date="2026-12-02T10:00:00")
        self.pull_request("fix/io", "fix(io)!: change the file format (#4)",
                          [("fix(io)!: change the file format", "2026-12-03T10:00:00"),
                           ("test: cover the new format", "2026-12-04T18:00:00")])
        self.pull_request("ci/cache", "Merge pull request #5 from someone/ci/cache",
                          [("ci: cache the build", "2026-12-04T19:00:00")])

        code, _, err = self.dev("release", "--no-fetch", "--date", "2026-12-05")
        self.assertEqual(code, 0, err)
        changelog = (self.repo / "CHANGELOG.md").read_text(encoding="utf-8")
        section = without_hashes(dev.latest_section(changelog)[1])
        self.assertEqual(section, textwrap.dedent("""\
            ## [0.2.0] - 2026-12-05

            _4 pull requests · 5 commits · 4 days (2026-12-01 → 2026-12-04)_

            ### Features (feat)

            - Load the layout from JSON. (#3, SHA)

            ### Fixes (fix)

            - **Breaking:** **io:** change the file format (#4, SHA)

            ### Documentation (docs)

            - explain the setup (#2, SHA)

            ### Other changes

            - Merge pull request #5 from someone/ci/cache (SHA)
            """))
        self.assertNotIn("chore(release)", section)
        self.assertTrue(changelog.startswith(dev.CHANGELOG_HEADER))

    def test_major_release_counts_its_series(self):
        def release(version: str, pr: int) -> str:
            code, _, err = self.dev("release", "--no-fetch", "--version", version, "--date", "2026-12-20")
            self.assertEqual(code, 0, err)
            self.merge(f"chore/release-v{version}", f"chore(release): v{version} (#{pr})")
            self.assertEqual(self.dev("tag", "--no-fetch")[0], 0)
            return dev.latest_section((self.repo / "CHANGELOG.md").read_text(encoding="utf-8"))[1]

        self.feature("feat/a", "feat", "Add A.", 1)
        release("0.1.0", 2)
        self.feature("feat/b", "feat", "Add B.", 3)
        section = release("1.0.0", 4)  # the whole 0.x series: initial import, A and B
        self.assertRegex(section, r"\n\n_1 pull request · 1 commit · [^\n]+_\n\n"
                                  r"_Since the start: 2 pull requests · 3 commits · [^\n]+_\n\n### ")

        self.feature("feat/c", "feat", "Add C.", 5)
        self.assertNotIn("Since", release("1.1.0", 6))  # not a major release
        self.feature("feat/d", "feat", "Add D.", 7)
        self.assertIn("\n_Since 1.0.0: 2 pull requests · 2 commits · ", release("2.0.0", 8))
        self.feature("feat/e", "feat", "Add E.", 9)
        self.assertNotIn("Since", release("3.0.0", 10))  # the series is the release itself

    def test_refuses_dirty_tree_and_wrong_branch(self):
        self.feature("feat/a", "feat", "Add A.", 1)
        write(self.repo / "scratch.txt", "x")
        code, _, err = self.dev("release", "--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("not clean", err)
        (self.repo / "scratch.txt").unlink()

        self.git("switch", "--quiet", "-c", "feat/other")
        code, _, err = self.dev("release", "--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("expected 'main'", err)

        # dry run still works and reports the problem
        code, out, _ = self.dev("release", "--no-fetch", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("A real release would stop here", out)

    def test_refuses_unpushed_main(self):
        self.commit_all("feat: local only")
        code, _, err = self.dev("release", "--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("not in sync with origin/main", err)

    def test_fetch_from_remote(self):
        self.feature("feat/a", "feat", "Add A.", 1)
        code, out, err = self.dev("release", "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertNotIn("A real release would stop here", out)

    def test_tag_refuses_commits_after_release(self):
        self.feature("feat/a", "feat", "Add A.", 1)
        self.release_and_merge("0.1.0", "2026-12-15", 2)
        self.feature("fix/b", "fix", "Fix B.", 3)
        code, _, err = self.dev("tag", "--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("commits after the release", err)

    def test_tag_accepts_default_merge_title(self):
        self.feature("feat/a", "feat", "Add A.", 1)
        code, _, err = self.dev("release", "--no-fetch", "--date", "2026-12-15")
        self.assertEqual(code, 0, err)
        self.merge("chore/release-v0.1.0", "Merge pull request #2 from someone/chore/release-v0.1.0")
        code, _, err = self.dev("tag", "--no-fetch")
        self.assertEqual(code, 0, err)

    def test_check_valid_branch(self):
        self.git("switch", "--quiet", "-c", "feat/json-layout")
        fragment(self.repo / dev.FRAGMENTS_DIR, "feat-json-layout", "feat", "Load the layout from JSON.")
        self.commit_all("feat: load the layout from json")
        self.commit_all("test: cover the json loader")
        code, out, err = self.dev("check")
        self.assertEqual(code, 0, out + err)
        self.assertIn("Commits:   2", out)

    def test_check_docs_branch_needs_no_fragment(self):
        self.git("switch", "--quiet", "-c", "docs/readme")
        self.commit_all("docs: explain the setup")
        code, out, err = self.dev("check")
        self.assertEqual(code, 0, out + err)

    def test_check_reports_problems(self):
        self.git("switch", "--quiet", "-c", "feat/Bad_Name")
        self.commit_all("Added the parser.")
        self.commit_all("fixup! Added the parser.")
        write(self.repo / dev.FRAGMENTS_DIR / "broken.md", "no front matter\n")
        self.commit_all("feat: add broken fragment")
        code, out, _ = self.dev("check")
        self.assertEqual(code, 1)
        for expected in ("branch 'feat/Bad_Name'", "'Added the parser.': expected", "fold it into its commit",
                         "broken.md: expected front matter"):
            self.assertIn(expected, out)

    def test_check_requires_fragment_on_feat(self):
        self.git("switch", "--quiet", "-c", "fix/crash")
        self.commit_all("fix: guard against empty input")
        code, out, _ = self.dev("check")
        self.assertEqual(code, 1)
        self.assertIn("needs a changelog fragment", out)

    def test_check_refuses_merge_commits_on_branch(self):
        self.git("switch", "--quiet", "-c", "docs/a")
        self.commit_all("docs: first")
        self.git("switch", "--quiet", "main")
        self.commit_all("docs: on main")
        self.git("push", "--quiet")
        self.git("switch", "--quiet", "docs/a")
        self.git("merge", "--quiet", "--no-ff", "-m", "Merge branch 'main' into docs/a", "main")
        code, out, _ = self.dev("check")
        self.assertEqual(code, 1)
        self.assertIn("is a merge commit", out)

    def test_check_on_main(self):
        code, _, err = self.dev("check")
        self.assertEqual(code, 1)
        self.assertIn("create a branch", err)

    def test_commit_msg_hook(self):
        code, _, err = self.dev("install-hook")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.dev("install-hook")[1].strip()[-len("already installed."):], "already installed.")

        write(self.repo / "a.txt", "a")
        self.git("add", "a.txt")
        rejected = subprocess.run(["git", "commit", "--quiet", "-m", "Added a file."], cwd=self.repo,
                                  capture_output=True, text=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("commit message rejected", rejected.stderr)
        self.git("commit", "--quiet", "-m", "docs: add a file")
        self.git("commit", "--quiet", "--allow-empty", "-m", "fixup! docs: add a file")  # allowed locally

    def test_install_hook_keeps_foreign_hook(self):
        hook = self.repo / ".git" / "hooks" / "commit-msg"
        write(hook, "#!/bin/sh\nexit 0\n")
        code, _, err = self.dev("install-hook")
        self.assertEqual(code, 1)
        self.assertIn("--force", err)
        code, _, err = self.dev("install-hook", "--force")
        self.assertEqual(code, 0, err)
        self.assertIn(dev.HOOK_MARKER, hook.read_text())

    def test_major_tag_hint(self):
        write(self.repo / dev.CONFIG_PATH, "[release]\nmajor_tag = true\n")
        self.commit_all("feat!: first stable api")
        self.git("push", "--quiet")
        code, _, err = self.dev("release", "--no-fetch", "--version", "1.0.0", "--date", "2026-12-15")
        self.assertEqual(code, 0, err)
        self.merge("chore/release-v1.0.0", "chore(release): v1.0.0 (#1)")
        code, out, err = self.dev("tag", "--no-fetch")
        self.assertEqual(code, 0, err)
        self.assertIn("git push -f origin v1", out)

        # the version of a clone comes from the release tag, also when the major tag is newer
        self.commit_all("docs: after the release")
        self.git("tag", "v1")
        self.assertRegex(dev.describe(self.repo), r"^v1\.0\.0-1-g[0-9a-f]+$")
        self.git("tag", "-d", "v1")
        self.git("reset", "--quiet", "--hard", "HEAD~1")

        # the printed command tags the release commit, not the v1.0.0 tag object
        self.assertIn('git tag -f -a v1 -m "v1 -> v1.0.0" "v1.0.0^{}"', out)
        self.git("tag", "-f", "-a", "v1", "-m", "v1 -> v1.0.0", "v1.0.0^{}")
        self.assertIn(f"object {self.git('rev-parse', 'HEAD').strip()}\ntype commit\n", self.git("cat-file", "-p", "v1"))


class InitTest(unittest.TestCase):
    """dev.py init and sync on a temporary project."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "demo"
        self.make_repo("main")

    def tearDown(self):
        self.tmp.cleanup()

    def make_repo(self, branch: str) -> None:
        subprocess.run(["git", "init", "--quiet", f"--initial-branch={branch}", str(self.repo)], check=True)
        for key, value in (("user.name", "Test"), ("user.email", "test@example.invalid"),
                           ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            self.git("config", key, value)

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True, text=True).stdout

    def commit_all(self, message: str) -> None:
        self.git("add", "--all")
        self.git("commit", "--quiet", "--allow-empty", "-m", message)

    def cmake_project(self, version: str) -> None:
        write(self.repo / "CMakeLists.txt", f"""
            cmake_minimum_required(VERSION 3.20)
            project(Demo VERSION {version} LANGUAGES CXX)
            """)
        self.commit_all("Initial import")

    def dev(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = dev.main(["-C", str(self.repo), *args])
        return code, out.getvalue(), err.getvalue()

    def read(self, relative: str) -> str:
        return (self.repo / relative).read_text(encoding="utf-8")

    # tests

    def test_list_presets(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(dev.main(["init", "--list"]), 0)
        self.assertIn("cpp", out.getvalue())
        self.assertIn("generic", out.getvalue())

    def test_init_cpp_project(self):
        self.cmake_project("1.2.0")
        code, out, err = self.dev("init")
        self.assertEqual(code, 0, err)
        self.assertIn("Preset:       cpp, detected from CMakeLists.txt", out)

        for path in ("AGENTS.md", "CLAUDE.md", "README.md", ".gitignore", ".gitattributes", ".editorconfig",
                     ".clang-format", ".dev-workflow/config.toml", ".dev-workflow/workflow.md",
                     ".changes/unreleased/.gitkeep", ".github/pull_request_template.md",
                     ".github/workflows/ci.yml", ".github/workflows/pr-lint.yml", ".github/workflows/release.yml",
                     "docs/adr/0000-template.md", "docs/architecture.md"):
            self.assertTrue((self.repo / path).is_file(), path)
        installed = [path for path in self.repo.rglob("*") if ".git" not in path.relative_to(self.repo).parts[:1]]
        self.assertFalse([path for path in installed if path.name.startswith("dot-") or path.name == "preset.toml"])
        for path in installed:
            if path.is_file():
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?<!\$)\{\{", path)

        self.assertEqual(self.read("CLAUDE.md"), "@AGENTS.md\n")
        self.assertIn("ctest --test-dir build", self.read("AGENTS.md"))
        self.assertIn("badge/version-1.2.0-blue", self.read("README.md"))
        self.assertEqual(self.read(".dev-workflow/workflow.md"),
                         dev.read_text(dev.WORKFLOW_SOURCE))
        ref = re.search(r"pr-lint\.yml@(\S+)", self.read(".github/workflows/pr-lint.yml"))[1]
        self.assertIn(f"dev-workflow-ref: {ref}", self.read(".github/workflows/pr-lint.yml"))
        self.assertIn(f"cmake-ci.yml@{ref}", self.read(".github/workflows/ci.yml"))
        self.assertIn(f"release.yml@{ref}", self.read(".github/workflows/release.yml"))
        self.assertIn(dev.HOOK_MARKER, self.read(".git/hooks/commit-msg"))

        # ready for 'release': every version file has exactly one version
        self.assertEqual(dev.project_version(self.repo, dev.load_config(self.repo).version_files), ("1.2.0", []))
        self.assertIn('git tag -a v1.2.0 -m "v1.2.0: baseline before dev-workflow" main', out)
        self.assertIn(f"git switch -c {dev.ADOPT_BRANCH}", out)

    def test_init_keeps_existing_files_and_can_run_again(self):
        self.cmake_project("1.2.0")
        write(self.repo / "AGENTS.md", "# Our own instructions\n")
        code, out, err = self.dev("init")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.read("AGENTS.md"), "# Our own instructions\n")
        self.assertIn("keep    AGENTS.md", out)
        self.assertIn("--- AGENTS.md (yours, kept)", out)

        code, out, err = self.dev("init")
        self.assertEqual(code, 0, err)
        self.assertNotIn("create  ", out)
        self.assertIn("same    CLAUDE.md", out)

    def test_init_updates_the_managed_workflow(self):
        write(self.repo / dev.MANAGED_WORKFLOW, "old rules\n")
        code, out, err = self.dev("init")
        self.assertEqual(code, 0, err)
        self.assertIn("update  .dev-workflow/workflow.md", out)
        self.assertEqual(self.read(".dev-workflow/workflow.md"), dev.read_text(dev.WORKFLOW_SOURCE))

    def test_init_without_a_matching_preset_uses_generic(self):
        code, out, err = self.dev("init")
        self.assertEqual(code, 0, err)
        self.assertIn("Preset:       generic", out)
        self.assertIn("no preset matches the project", out)
        self.assertIn("build-test.yml@", self.read(".github/workflows/ci.yml"))
        self.assertNotIn("CMakeLists", self.read(".dev-workflow/config.toml"))
        self.assertIn("Set setup-command, build-command and test-command", out)
        self.assertNotIn("Baseline tag", out)  # no commits yet

    def test_given_preset_wins_with_a_warning(self):
        self.cmake_project("1.2.0")
        code, out, err = self.dev("init", "generic", "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("Preset:       generic, given", out)
        self.assertIn("suggest the preset cpp", out)

        self.git("rm", "--quiet", "CMakeLists.txt")
        code, out, err = self.dev("init", "cpp", "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("expects CMakeLists.txt", out)

        code, _, err = self.dev("init", "cobol")
        self.assertEqual(code, 1)
        self.assertIn("unknown preset 'cobol'", err)

    def test_dry_run_writes_nothing(self):
        self.cmake_project("1.2.0")
        code, out, err = self.dev("init", "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("dry run: nothing is written", out)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertFalse((self.repo / ".git" / "hooks" / "commit-msg").exists())

    def test_master_branch_and_short_version(self):
        self.tmp.cleanup()
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "demo"
        self.make_repo("master")
        self.cmake_project("1.0")
        code, out, err = self.dev("init")
        self.assertEqual(code, 0, err)
        self.assertIn("git branch -m master main", out)
        self.assertIn("CMakeLists.txt: no X.Y.Z version", out)
        self.assertIn("No version found and no release tag", out)

    def test_existing_readme_without_badge(self):
        self.cmake_project("1.2.0")
        write(self.repo / "README.md", "# Demo\n")
        code, out, err = self.dev("init", "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("README.md: no version badge", out)

    def test_refuses_dev_workflow_itself(self):
        code, _, err = self.dev_in(dev.DEV_ROOT, "init", "--dry-run")
        self.assertEqual(code, 1)
        self.assertIn("dev-workflow itself", err)

    def dev_in(self, directory: Path, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = dev.main(["-C", str(directory), *args])
        return code, out.getvalue(), err.getvalue()

    def test_sync(self):
        code, _, err = self.dev("sync")
        self.assertEqual(code, 1)
        self.assertIn("'init' first", err)

        self.assertEqual(self.dev("init")[0], 0)
        self.assertEqual(self.dev("sync", "--check")[0], 0)
        write(self.repo / dev.MANAGED_WORKFLOW, "old rules\n")
        code, out, _ = self.dev("sync", "--check")
        self.assertEqual(code, 1)
        self.assertIn("-old rules", out)
        self.assertEqual(self.read(".dev-workflow/workflow.md"), "old rules\n")

        code, out, err = self.dev("sync")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.read(".dev-workflow/workflow.md"), dev.read_text(dev.WORKFLOW_SOURCE))
        self.assertIn("is up to date", self.dev("sync")[1])


class TemplateTest(unittest.TestCase):
    def test_every_preset_renders(self):
        values = {key: "x" for key in ("project", "version", "ref", "dev_py", "build_command", "test_command",
                                       "preset")}
        for preset in dev.load_presets().values():
            files = dev.template_files(preset)
            for required in (dev.CONFIG_PATH, Path(".github/workflows/ci.yml"), Path("AGENTS.md")):
                self.assertIn(required, files, preset.name)
            for relative, source in files.items():
                text = dev.render(dev.read_text(source), values, str(source))
                self.assertNotRegex(text, r"(?<!\$)\{\{", (preset.name, relative))
            dev.parse_config(dev.read_text(files[dev.CONFIG_PATH]))
            for path in preset.notes:
                self.assertIn(Path(path), files, (preset.name, path))

    def test_render(self):
        self.assertEqual(dev.render("a {{name}} ${{ github.ref }}", {"name": "b"}, "t"), "a b ${{ github.ref }}")
        with self.assertRaises(dev.DevError):
            dev.render("{{unknown}}", {}, "t")

    def test_install_path(self):
        self.assertEqual(dev.install_path(Path("dot-gitignore")), Path(".gitignore"))
        self.assertEqual(dev.install_path(Path(".github/workflows/ci.yml")), Path(".github/workflows/ci.yml"))
        self.assertEqual(dev.install_path(Path("docs/dot-x/dot-y")), Path("docs/.x/.y"))

    def test_dev_py_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "dev-workflow").mkdir()
            (base / "demo").mkdir()
            self.assertEqual(dev.dev_py_command(base / "demo", base / "dev-workflow"),
                             ("../dev-workflow/tools/dev.py", None))
            (base / "elsewhere" / "demo").mkdir(parents=True)
            command, warning = dev.dev_py_command(base / "elsewhere" / "demo", base / "dev-workflow")
            self.assertTrue(command.endswith("dev-workflow/tools/dev.py"))
            self.assertIn("not cloned next to the project", warning)


REAL_GH_API = dev.gh_api  # GitHubTest replaces dev.gh_api with FakeGitHub


class FakeGitHub:
    """Enough of the GitHub REST API for dev.py github; records every call."""

    def __init__(self, repository: str = "acme/demo"):
        self.prefix = f"repos/{repository}"
        self.repo = {"default_branch": "main", "allow_merge_commit": True, "allow_squash_merge": True,
                     "allow_rebase_merge": True, "merge_commit_title": "MERGE_MESSAGE",
                     "merge_commit_message": "PR_TITLE", "delete_branch_on_merge": False}
        self.rulesets: dict[int, dict] = {}
        self.pulls: list[dict] = []
        self.check_runs: dict[str, list[dict]] = {}
        self.calls: list[tuple[str, str]] = []

    def writes(self) -> list[tuple[str, str]]:
        return [call for call in self.calls if call[0] != "GET"]

    def __call__(self, method: str, endpoint: str, body: dict | None = None):
        self.calls.append((method, endpoint))
        path = endpoint[len(self.prefix):]
        if (method, path) == ("GET", ""):
            return dict(self.repo)
        if (method, path) == ("PATCH", ""):
            self.repo.update(body)
            return dict(self.repo)
        if (method, path) == ("GET", "/rulesets?per_page=100"):
            return [{"id": id_, "name": r["name"], "source_type": "Repository"} for id_, r in self.rulesets.items()]
        if method == "POST" and path == "/rulesets":
            id_ = 100 + len(self.rulesets)
            self.rulesets[id_] = {"id": id_, **body}
            return self.rulesets[id_]
        if path.startswith("/rulesets/"):
            id_ = int(path.split("/")[2])
            if method == "PUT":
                self.rulesets[id_] = {"id": id_, **body}
            return json.loads(json.dumps(self.rulesets[id_]))
        if path.startswith("/pulls?"):
            return self.pulls[:1]
        if path.startswith("/pulls/"):
            return next(pull for pull in self.pulls if pull["number"] == int(path.split("/")[2]))
        if path.startswith("/commits/"):
            return {"check_runs": self.check_runs.get(path.split("/")[2], [])}
        raise AssertionError(f"unexpected call {method} {endpoint}")

    def pull_request(self, number: int, sha: str, runs: list[tuple[str, str, str | None]]) -> None:
        self.pulls.insert(0, {"number": number, "head": {"sha": sha}})
        self.check_runs[sha] = [{"name": name, "status": status, "conclusion": conclusion, "app": {"id": 15368}}
                                for name, status, conclusion in runs]


class GitHubTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "demo"
        subprocess.run(["git", "init", "--quiet", "--initial-branch=main", str(self.repo)], check=True)
        subprocess.run(["git", "remote", "add", "origin", "git@github.com:acme/demo.git"], cwd=self.repo, check=True)
        self.github = FakeGitHub()
        patcher = mock.patch.object(dev, "gh_api", self.github)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def dev(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = dev.main(["-C", str(self.repo), *args])
        return code, out.getvalue(), err.getvalue()

    def ruleset(self) -> dict:
        self.assertEqual(len(self.github.rulesets), 1)
        return next(iter(self.github.rulesets.values()))

    @staticmethod
    def rule(ruleset: dict, kind: str) -> dict | None:
        return next((rule for rule in ruleset["rules"] if rule["type"] == kind), None)

    def test_settings_and_ruleset(self):
        code, out, err = self.dev("github")
        self.assertEqual(code, 0, err)
        for key, value in dev.GITHUB_SETTINGS.items():
            self.assertEqual(self.github.repo[key], value, key)
        ruleset = self.ruleset()
        self.assertEqual(ruleset["name"], "protect-main")
        self.assertEqual(ruleset["conditions"]["ref_name"]["include"], ["~DEFAULT_BRANCH"])
        self.assertIsNotNone(self.rule(ruleset, "deletion"))
        self.assertIsNotNone(self.rule(ruleset, "non_fast_forward"))
        self.assertEqual(self.rule(ruleset, "pull_request")["parameters"]["allowed_merge_methods"], ["merge"])
        self.assertIsNone(self.rule(ruleset, "required_status_checks"))
        self.assertIn("github --require-checks", out)

        self.github.calls.clear()
        code, out, err = self.dev("github")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.github.writes(), [])
        self.assertIn("Nothing to change on GitHub.", out)

    def test_keeps_the_choices_of_the_project(self):
        self.github.rulesets[7] = {"id": 7, "name": "protect-main", "target": "branch", "enforcement": "active",
                                   "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole"}],
                                   "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
                                   "rules": [{"type": "creation"},
                                             {"type": "pull_request", "parameters": {
                                                 "required_approving_review_count": 1,
                                                 "allowed_merge_methods": ["squash"]}},
                                             {"type": "required_status_checks", "parameters": {
                                                 "strict_required_status_checks_policy": False,
                                                 "required_status_checks": [{"context": "old"}]}}]}
        code, _, err = self.dev("github")
        self.assertEqual(code, 0, err)
        self.assertIn(("PUT", "repos/acme/demo/rulesets/7"), self.github.calls)
        ruleset = self.ruleset()
        self.assertEqual(ruleset["bypass_actors"], [{"actor_id": 5, "actor_type": "RepositoryRole"}])
        self.assertIsNotNone(self.rule(ruleset, "creation"))
        parameters = self.rule(ruleset, "pull_request")["parameters"]
        self.assertEqual((parameters["required_approving_review_count"], parameters["allowed_merge_methods"]),
                         (1, ["merge"]))
        self.assertEqual(self.rule(ruleset, "required_status_checks")["parameters"]["required_status_checks"],
                         [{"context": "old"}])

    def test_require_checks(self):
        self.github.pull_request(3, "abc", [("pr-lint / branch, commits, fragment, title", "completed", "success"),
                                            ("build / build and test (ubuntu-latest)", "completed", "failure"),
                                            ("release / GitHub Release", "completed", "skipped")])
        code, out, err = self.dev("github", "--require-checks")
        self.assertEqual(code, 0, err)
        parameters = self.rule(self.ruleset(), "required_status_checks")["parameters"]
        self.assertTrue(parameters["strict_required_status_checks_policy"])
        self.assertEqual(parameters["required_status_checks"],
                         [{"context": "build / build and test (ubuntu-latest)", "integration_id": 15368},
                          {"context": "pr-lint / branch, commits, fragment, title", "integration_id": 15368}])
        self.assertIn("from #3", out)
        self.assertNotIn("github --require-checks", out)

        self.github.calls.clear()
        self.github.pull_request(4, "def", [("only-on-4", "completed", "success")])
        code, _, err = self.dev("github", "--require-checks", "--pr", "3")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.github.writes(), [])  # the same checks again: nothing to change

    def test_require_checks_needs_finished_ci(self):
        code, _, err = self.dev("github", "--require-checks")
        self.assertEqual((code, "no Pull Request yet" in err), (1, True), err)
        self.github.pull_request(1, "abc", [("build", "in_progress", None)])
        code, _, err = self.dev("github", "--require-checks")
        self.assertEqual((code, "still running on #1" in err), (1, True), err)
        code, _, err = self.dev("github", "--pr", "1")
        self.assertEqual((code, "--require-checks" in err), (1, True), err)
        self.assertEqual(self.github.writes(), [])

    def test_dry_run_changes_nothing(self):
        code, out, err = self.dev("github", "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("Ruleset:    protect-main for the default branch: create", out)
        self.assertEqual(self.github.writes(), [])

    def test_refuses_other_default_branch_and_remotes(self):
        self.github.repo["default_branch"] = "master"
        code, _, err = self.dev("github")
        self.assertEqual((code, "default branch of acme/demo is 'master'" in err), (1, True), err)
        subprocess.run(["git", "remote", "set-url", "origin", "https://gitlab.com/acme/demo.git"],
                       cwd=self.repo, check=True)
        code, _, err = self.dev("github")
        self.assertEqual((code, "does not point to a github.com" in err), (1, True), err)
        subprocess.run(["git", "remote", "remove", "origin"], cwd=self.repo, check=True)
        code, _, err = self.dev("github")
        self.assertEqual((code, "gh repo create" in err), (1, True), err)
        self.assertEqual(self.github.writes(), [])

    def test_init_with_and_without_github(self):
        code, out, err = self.dev("init")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.github.calls, [])
        self.assertIn("github                  # merge commits only", out)

        code, out, err = self.dev("init", "--github")
        self.assertEqual(code, 0, err)
        self.assertIn(("POST", "repos/acme/demo/rulesets"), self.github.calls)
        self.assertNotIn("github                  # merge commits only", out)
        self.assertIn("github --require-checks", out)

        self.github.repo["default_branch"] = "master"
        code, out, err = self.dev("init", "--github")
        self.assertEqual(code, 0, err)  # GitHub problems are warnings in init
        self.assertIn("GitHub settings not applied", out)

    def test_gh_missing(self):
        with mock.patch.object(dev.shutil, "which", return_value=None):
            with self.assertRaises(dev.DevError) as raised:
                REAL_GH_API("GET", "repos/acme/demo")
        self.assertIn("cli.github.com", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
