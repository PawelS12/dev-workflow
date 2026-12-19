# dev-workflow

[![CI](https://github.com/PawelS12/dev-workflow/actions/workflows/self-ci.yml/badge.svg?branch=main)](https://github.com/PawelS12/dev-workflow/actions/workflows/self-ci.yml)
[![version](https://img.shields.io/badge/version-0.2.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/github/license/PawelS12/dev-workflow)](LICENSE)

> **Status:** work in progress. See the [roadmap](docs/roadmap.md).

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
- **Tooling** *(in progress)*: `tools/dev.py`, a small CLI (`init`, `sync`, `check`, `install-hook`, `release`, `tag`) with no dependencies beyond Python 3.11+. Releases go through a Pull Request ([ADR 0006](docs/adr/0006-release-through-pull-request.md)). Language-agnostic: each project describes its version files in `.dev-workflow/config.toml` ([ADR 0002](docs/adr/0002-language-agnostic.md)). The changelog lists every merged Pull Request by type, with the number of commits and days of work per version ([ADR 0008](docs/adr/0008-changelog-lists-every-pull-request.md)).
- **CI**: reusable GitHub Actions workflows consumed with a single `uses:` line, so no git submodules are needed ([ADR 0001](docs/adr/0001-no-submodules.md), [docs/ci.md](docs/ci.md)).

## How it will be used in a project

Clone this repository once, next to your projects, and set a project up:

```bash
git clone https://github.com/PawelS12/dev-workflow.git
cd my-project
python ../dev-workflow/tools/dev.py init      # AGENTS.md, CLAUDE.md, .dev-workflow/, CI callers, hook
```

CI calls the shared workflows ([docs/ci.md](docs/ci.md)):

```yaml
# my-project/.github/workflows/ci.yml
on: [pull_request, push]
jobs:
  pr-lint:
    uses: PawelS12/dev-workflow/.github/workflows/pr-lint.yml@v1
  build:
    uses: PawelS12/dev-workflow/.github/workflows/cmake-ci.yml@v1
```

Daily work and releases:

```bash
python ../dev-workflow/tools/dev.py install-hook       # once per clone: reject badly formatted commit messages
python ../dev-workflow/tools/dev.py check              # before a PR: branch name, every commit, fragment
python ../dev-workflow/tools/dev.py release --dry-run  # preview the next version and changelog section
python ../dev-workflow/tools/dev.py release            # branch chore/release-vX.Y.Z: version files, CHANGELOG.md
git push -u origin chore/release-vX.Y.Z                # then open and merge the release Pull Request
git switch main && git pull
python ../dev-workflow/tools/dev.py tag                # annotated tag vX.Y.Z on the merge commit
git push origin vX.Y.Z                                 # CI builds, tests and creates the GitHub Release
python ../dev-workflow/tools/dev.py sync               # after updating dev-workflow: refresh managed files
```

## Documentation

| Document | Contents |
|---|---|
| [docs/workflow.md](docs/workflow.md) | Branches, commit messages, changelog fragments, versioning, rules for AI agents |
| [docs/ci.md](docs/ci.md) | Shared CI workflows: how to call them, inputs, required checks |
| [docs/architecture.md](docs/architecture.md) | Diagrams: how a project uses dev-workflow, history of main, releases |
| [docs/roadmap.md](docs/roadmap.md) | Planned architecture and implementation stages |
| [docs/adr/](docs/adr/) | Architecture Decision Records |
| [AGENTS.md](AGENTS.md) | Instructions for AI agents working on this repository |

## License

[MIT](LICENSE)
