# dev-workflow

[![CI](https://github.com/PawelS12/dev-workflow/actions/workflows/self-ci.yml/badge.svg?branch=main)](https://github.com/PawelS12/dev-workflow/actions/workflows/self-ci.yml)
[![version](https://img.shields.io/badge/version-0.4.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/github/license/PawelS12/dev-workflow)](LICENSE)

Shared tooling and conventions for my projects: branch and commit rules, changelog generation, versioned releases, reusable GitHub Actions workflows and instructions for AI coding agents.

```mermaid
flowchart LR
    branch["branch +<br/>fragment"] --> pr["Pull Request<br/>+ CI"] --> main["merge<br/>to main"]
    main --> release["dev.py release<br/>release PR"] --> tag["dev.py tag"] --> gh["GitHub Release"]
```

How it all fits together: [docs/architecture.md](docs/architecture.md).

## Why

Each project should follow the same, predictable workflow without copy-pasting scripts between repositories. This repository is the single source of that workflow:

- **Conventions**: branch names, commit messages, changelog fragments, versioning, rules for AI agents ([docs/workflow.md](docs/workflow.md)). Installed in every project as `.dev-workflow/workflow.md` and referenced from its `AGENTS.md` ([ADR 0004](docs/adr/0004-agent-instructions.md)).
- **Tooling**: `tools/dev.py`, a small CLI with no dependencies beyond Python 3.11+ ([commands](#commands)). Releases go through a Pull Request ([ADR 0006](docs/adr/0006-release-through-pull-request.md)). Language-agnostic: each project describes its version files in `.dev-workflow/config.toml` ([ADR 0002](docs/adr/0002-language-agnostic.md)). The changelog lists every merged Pull Request by type, with the number of commits and days of work per version ([ADR 0008](docs/adr/0008-changelog-lists-every-pull-request.md)).
- **CI**: reusable GitHub Actions workflows consumed with a single `uses:` line, so no git submodules are needed ([ADR 0001](docs/adr/0001-no-submodules.md), [docs/ci.md](docs/ci.md)).
- **Claude Code**: a plugin with the skills `/dev-workflow:release` and `/dev-workflow:adopt`, which run `dev.py` step by step and ask before every push ([claude-plugin/](claude-plugin/), [ADR 0007](docs/adr/0007-claude-code-plugin.md)). Everything works without it.

## Commands

Run from a project, with the clone of this repository next to it: `python ../dev-workflow/tools/dev.py <command>`. `-C DIR` runs in another repository.

| Command | When | What it does |
|---|---|---|
| `init [PRESET] [--github] [--dry-run]` | once per project | sets the project up from the [templates](templates/) of a language preset: `AGENTS.md`, `CLAUDE.md`, `.dev-workflow/`, workflow callers, `.changes/unreleased/`, the hook; never overwrites a file, shows the differences ([ADR 0009](docs/adr/0009-project-templates-and-presets.md)); `--github` also runs `github` |
| `init --list` | | lists the presets: `cpp`, and `generic` when nothing else matches |
| `github [--dry-run]` | once per repository | through the GitHub CLI: merge commits only, titled after the PR; delete merged branches; ruleset `protect-main` (PR required, no force push, no deletion); keeps the project's own rules ([ADR 0010](docs/adr/0010-github-settings-through-gh.md)) |
| `github --require-checks [--pr N]` | after CI ran on a PR | also requires the checks that ran on the newest (or given) Pull Request, up to date with `main` |
| `sync [--check]` | after updating the clone | refreshes the managed `.dev-workflow/workflow.md`; `--check` only reports |
| `install-hook [--force]` | once per clone | installs the `commit-msg` hook, which rejects badly formatted commit messages; `--force` replaces a foreign hook |
| `check [--base REF] [--branch NAME]` | before a Pull Request | validates the branch name, every commit since `main`, the fragment of a `feat`/`fix` branch and all fragments |
| `commit-msg FILE` | called by the hook | validates one commit message |
| `release --dry-run` | before a release | shows the next version and the changelog section; changes nothing |
| `release [--version X.Y.Z] [--date YYYY-MM-DD]` | to release | creates the branch `chore/release-vX.Y.Z` with the version files, the changelog section and the removed fragments; never pushes |
| `tag` | after the release PR is merged | creates the annotated tag `vX.Y.Z` on `main` and prints the push commands |

`release` and `tag` fetch `origin` first; `--no-fetch` skips it.

## Using it in a project

Clone this repository once, next to your projects, and set a project up on a branch:

```bash
git clone https://github.com/PawelS12/dev-workflow.git
cd my-project
git switch -c chore/adopt-dev-workflow
python ../dev-workflow/tools/dev.py init               # or: init cpp; init --dry-run to preview
```

`init` lists what it created and kept, and prints what is left to you: filling in `AGENTS.md` and `README.md`, renaming `master`, the baseline tag. Commit as `chore: adopt dev-workflow`, apply the GitHub settings with `dev.py github` (needs [`gh`](https://cli.github.com) and `gh auth login`), push and open the Pull Request; when its CI has finished, `dev.py github --require-checks`, then merge.

CI calls the shared workflows through the callers `init` creates in `.github/workflows/` ([docs/ci.md](docs/ci.md)). They pin the version of your clone: `@v1` from 1.0.0, the exact tag such as `@v0.3.0` before ([details](docs/ci.md#before-v1)).

A release, step by step ([workflow.md](docs/workflow.md#changelog-and-versions)):

```bash
python ../dev-workflow/tools/dev.py release --dry-run  # preview; add fragments for changes described only by a PR title
python ../dev-workflow/tools/dev.py release            # branch chore/release-vX.Y.Z
git push -u origin chore/release-vX.Y.Z                # open the PR 'chore(release): vX.Y.Z' and merge it
git switch main && git pull
python ../dev-workflow/tools/dev.py tag                # annotated tag vX.Y.Z on the merge commit
git push origin vX.Y.Z                                 # CI builds, tests and creates the GitHub Release
```

## Claude Code

With the plugin, Claude Code runs the procedures for you and asks before every push, tag and Pull Request:

```
/plugin marketplace add PawelS12/dev-workflow
/plugin install dev-workflow@dev-workflow
```

`/dev-workflow:adopt` sets a project up (`init`, `AGENTS.md` from the code, `master` → `main`, baseline tag, GitHub settings, adoption Pull Request); `/dev-workflow:release` releases it (dry run and changelog review, release Pull Request, tag after your merge, GitHub Release). Details: [claude-plugin/README.md](claude-plugin/README.md).

## Development

```bash
python tools/dev.py install-hook         # once per clone
python -m unittest discover -s tests     # tests of dev.py
python tools/dev.py check                # before committing
```

Rules for changes to this repository are in [AGENTS.md](AGENTS.md).

## Documentation

| Document | Contents |
|---|---|
| [docs/workflow.md](docs/workflow.md) | Branches, commit messages, changelog fragments, versioning, rules for AI agents |
| [docs/ci.md](docs/ci.md) | Shared CI workflows: how to call them, inputs, required checks |
| [docs/architecture.md](docs/architecture.md) | Diagrams: how a project uses dev-workflow, history of main, releases |
| [docs/roadmap.md](docs/roadmap.md) | Planned architecture and implementation stages |
| [docs/adr/](docs/adr/) | Architecture Decision Records |
| [templates/](templates/) | Files `dev.py init` copies into a project; how to add a preset |
| [claude-plugin/](claude-plugin/) | Claude Code plugin: the skills `release` and `adopt`, installation |
| [AGENTS.md](AGENTS.md) | Instructions for AI agents working on this repository |

## License

[MIT](LICENSE)
