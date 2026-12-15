# dev-workflow

Shared tooling and conventions for my projects: branch and commit rules, changelog generation, versioned releases and reusable GitHub Actions workflows.

> **Status:** work in progress. See the [roadmap](docs/roadmap.md).

## Why

Each project should follow the same, predictable workflow without copy-pasting scripts between repositories. This repository is the single source of that workflow:

- **Conventions**: branch names, commit messages, changelog fragments, versioning ([docs/workflow.md](docs/workflow.md)).
- **Tooling** *(planned)*: `tools/dev.py`, a small CLI (`init`, `check`, `release`) built on [git-cliff](https://git-cliff.org).
- **CI** *(planned)*: reusable GitHub Actions workflows consumed with a single `uses:` line, so no git submodules are needed ([ADR 0001](docs/adr/0001-no-submodules.md)).

## How it will be used in a project

```yaml
# <project>/.github/workflows/ci.yml
on: [pull_request, push]
jobs:
  ci:
    uses: PawelS12/dev-workflow/.github/workflows/cmake-ci.yml@v1
```

```bash
python ../dev-workflow/tools/dev.py release --dry-run   # preview the next changelog section
python ../dev-workflow/tools/dev.py release             # bump version, update CHANGELOG.md, commit and tag
git push --follow-tags                                  # publish; CI creates the GitHub Release
```

## Documentation

| Document | Contents |
|---|---|
| [docs/workflow.md](docs/workflow.md) | Branches, commit messages, changelog fragments, versioning |
| [docs/roadmap.md](docs/roadmap.md) | Planned architecture and implementation stages |
| [docs/adr/](docs/adr/) | Architecture Decision Records |

## License

[MIT](LICENSE)
