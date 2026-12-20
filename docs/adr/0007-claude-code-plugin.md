# ADR 0007: Claude Code skills as a plugin in this repository, on top of dev.py

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The release of v0.2.0 was carried out step by step in a conversation with Claude Code: preview, comparing commits with fragments, consent before each push, waiting for CI, tagging after the merge, checking the GitHub Release. The same applies to adopting dev-workflow in a project, where some steps need judgement: writing `AGENTS.md` from the project's code, merging an existing `.gitignore`, describing the architecture.

Claude Code skills package such procedures as instructions for the agent. They cannot replace `dev.py`: GitHub Actions, people in a terminal and other agents (Codex, Cursor) cannot run a skill, and the mechanical parts must be deterministic and tested.

The skills could live in this repository or in a separate repository of Claude Code plugins.

## Decision

- `dev.py` stays the engine: every mechanical step (version, changelog, tags, templates, checks) is a tested command that works without Claude.
- Claude Code skills orchestrate `dev.py` and add judgement and the consent steps of [workflow.md](../workflow.md):
  - `release`: dry run, compare commits with fragments, prepare the release PR, wait for CI, tag after the merge, verify the GitHub Release; ask before every push,
  - `adopt`: run `dev.py init`, fill in `AGENTS.md` from the project, merge existing files, propose diagrams, optionally configure GitHub with `gh`,
  - later possibly `start`: create a correctly named branch and the fragment skeleton.
- The skills are packaged as a Claude Code plugin in this repository (`claude-plugin/`), versioned and released together with `dev.py`, the shared workflows and the rules.
- If unrelated plugins appear later, a separate catalog repository (a plugin marketplace) lists them and points to this repository for the dev-workflow plugin.

## Consequences

- A change to a `dev.py` command and the skill that calls it lands in one Pull Request and one release; no compatibility matrix between repositories.
- The plugin is part of what projects use: changes to it are `feat`/`fix` with a changelog fragment.
- Everything still works without Claude Code; the skills only make the agent follow the procedure.
- The exact plugin format and installation follow the Claude Code documentation; it is checked when the plugin is built (stage 6b).

## Implementation (2026-12-20)

- The plugin is `claude-plugin/` (manifest `.claude-plugin/plugin.json`, skills `skills/<name>/SKILL.md`), invoked as `/dev-workflow:release` and `/dev-workflow:adopt`. The repository root is also its marketplace (`.claude-plugin/marketplace.json`, source `./claude-plugin`): `/plugin marketplace add PawelS12/dev-workflow`.
- Claude Code copies only the plugin directory when installing it, so the skills do not ship `dev.py`: they run it from the local clone named in the project's `AGENTS.md` (`../dev-workflow` by default), as [ADR 0001](0001-no-submodules.md) intends.
- `plugin.json` carries the version of dev-workflow and is a version file of `dev.py release`; users get a new plugin version with each release. The marketplace entry has no version of its own.
- `tests/test_plugin.py` checks the manifests, the skill front matter and that every `dev.py` command and option a skill uses exists.
