"""Tests of tools/dev.py. Run: python -m unittest discover -s tests"""

from __future__ import annotations

import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
