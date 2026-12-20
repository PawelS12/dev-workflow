# dev-workflow plugin for Claude Code

Skills that let Claude Code run the dev-workflow procedures step by step ([ADR 0007](../docs/adr/0007-claude-code-plugin.md)). They call `tools/dev.py` from your local clone of dev-workflow and ask before every push, tag, Pull Request and GitHub change; everything they do can also be done by hand with `dev.py`.

| Skill | Command | What it does |
|---|---|---|
| `release` | `/dev-workflow:release [X.Y.Z]` | dry run and changelog review, release Pull Request, CI, tag after your merge, GitHub Release |
| `adopt` | `/dev-workflow:adopt [preset]` | `dev.py init`, `AGENTS.md` written from the code, existing files merged, `master` → `main`, baseline tag, GitHub settings, adoption Pull Request |

Claude also uses them when you ask in your own words, e.g. "release the project" or "set this project up with dev-workflow".

## Install

In Claude Code:

```
/plugin marketplace add PawelS12/dev-workflow
/plugin install dev-workflow@dev-workflow
```

The skills need a clone of dev-workflow next to the project (`../dev-workflow`), the GitHub CLI `gh` logged in, and Python 3.11+.

Updates come with each release of dev-workflow: the plugin version follows the dev-workflow version. Refresh with `claude plugin marketplace update dev-workflow` and `claude plugin update dev-workflow@dev-workflow`.

## Develop

Run Claude Code with the plugin from this directory, and reload after changes with `/reload-plugins`:

```bash
claude --plugin-dir ./claude-plugin
claude plugin validate ./claude-plugin
```

Changes to the plugin are what projects use: they are `feat` or `fix` with a changelog fragment. `tests/test_plugin.py` checks the manifests, the skill front matter, and that the skills only call `dev.py` commands that exist.
