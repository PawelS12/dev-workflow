"""Tests of the Claude Code plugin in claude-plugin/ (ADR 0007). Run: python -m unittest discover -s tests"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import dev  # noqa: E402

PLUGIN = ROOT / "claude-plugin"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RESERVED_PREFIXES = ("claude-", "anthropic-", "anthropics-", "cc-plugin-")


def front_matter(path: Path) -> tuple[dict[str, str], str]:
    """Simple `key: value` front matter of a SKILL.md, and the body."""
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text.replace("\r\n", "\n"), re.DOTALL)
    if not match:
        raise AssertionError(f"{path}: no front matter")
    fields = {}
    for line in match[1].splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields, match[2]


class PluginTest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.marketplace = json.loads(MARKETPLACE.read_text(encoding="utf-8"))
        self.skills = sorted(path.parent.name for path in (PLUGIN / "skills").glob("*/SKILL.md"))

    def test_manifest(self):
        name = self.manifest["name"]
        self.assertRegex(name, NAME_RE)
        self.assertFalse(name.startswith(RESERVED_PREFIXES))
        dev.parse_version(self.manifest["version"])
        for key in ("description", "author", "repository", "license"):
            self.assertIn(key, self.manifest)

    def test_version_follows_the_release(self):
        """dev.py release updates plugin.json with the other version files, so they always agree."""
        config = dev.load_config(ROOT)
        paths = [entry["path"] for entry in config.version_files]
        self.assertIn("claude-plugin/.claude-plugin/plugin.json", paths)
        versions = set()
        for entry in config.version_files:
            text = (ROOT / entry["path"]).read_text(encoding="utf-8")
            versions.update(re.findall(entry["pattern"], text))
        self.assertEqual(versions, {self.manifest["version"]})

    def test_marketplace(self):
        self.assertRegex(self.marketplace["name"], NAME_RE)
        self.assertIn("name", self.marketplace["owner"])
        [entry] = self.marketplace["plugins"]
        self.assertEqual(entry["name"], self.manifest["name"])
        self.assertTrue(entry["source"].startswith("./"))
        self.assertNotIn("..", entry["source"])
        self.assertEqual((ROOT / entry["source"]).resolve(), PLUGIN.resolve())
        self.assertNotIn("version", entry)  # plugin.json holds the version; two copies would disagree

    def test_skills(self):
        self.assertEqual(self.skills, ["adopt", "release"])
        for skill in self.skills:
            fields, body = front_matter(PLUGIN / "skills" / skill / "SKILL.md")
            self.assertEqual(fields.get("name"), skill)
            self.assertGreater(len(fields.get("description", "")), 50, skill)
            self.assertLessEqual(len(fields["description"]), 1024, skill)
            self.assertIn("$ARGUMENTS", body, skill)
            self.assertIn("Never merge", body, skill)

    def test_skills_call_existing_commands(self):
        """Every `<dev.py> command --option` in a skill exists in dev.py."""
        parsers = dev.build_parser()._subparsers._group_actions[0].choices
        for skill in self.skills:
            body = (PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            calls = re.findall(r"<dev\.py> ([a-z][\w-]*)([^`\n]*)", body)
            self.assertTrue(calls, skill)
            for command, rest in calls:
                self.assertIn(command, parsers, (skill, command))
                for option in re.findall(r"--[\w-]+", rest):
                    self.assertIn(option, parsers[command]._option_string_actions, (skill, command, option))

    def test_skills_reference_other_skills_by_their_command(self):
        for skill in self.skills:
            body = (PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            for name in re.findall(r"/dev-workflow:([\w-]+)", body):
                self.assertIn(name, self.skills, skill)


if __name__ == "__main__":
    unittest.main()
