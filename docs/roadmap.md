# Roadmap

## Responsibilities

| Where | What | Why |
|---|---|---|
| Local, `dev.py release` | bump version, generate `CHANGELOG.md`, commit `chore(release): vX.Y.Z`, create an annotated tag | the changelog lands through a normal commit; CI never pushes to the protected `main` |
| GitHub Actions, tag `v*` pushed | build and test, create the GitHub Release with notes from the changelog | a release is published only if the build passes |
| GitHub Actions, every PR | build, tests, formatting check, branch name and PR title check | enforces [workflow.md](workflow.md) automatically |

## Target layout

```
dev-workflow/
├── cliff.toml                    # default git-cliff config (Conventional Commits -> Keep a Changelog)
├── tools/dev.py                  # CLI: init | check | release (Python standard library only)
├── templates/                    # copied into a project by `dev.py init`
│   ├── .github/pull_request_template.md
│   ├── .github/workflows/{ci,pr-lint,release}.yml   # thin callers of the reusable workflows
│   ├── .changes/unreleased/.gitkeep
│   ├── docs/adr/0000-template.md
│   └── .clang-format, .editorconfig, .gitignore
├── hooks/commit-msg              # optional local commit message validation
├── .github/workflows/            # reusable workflows (on: workflow_call)
│   ├── cmake-ci.yml              # ubuntu + windows: configure, build, ctest; clang-format check
│   ├── pr-lint.yml               # branch name and PR title
│   ├── release.yml               # build, test, git-cliff --latest, GitHub Release
│   └── self-ci.yml               # tests of this repository
├── tests/                        # unit tests of dev.py
└── docs/
```

## `dev.py`

- `init`: copy templates into a project (never overwrite, show differences), install the `commit-msg` hook, create `.changes/unreleased/`.
- `check`: validate the current branch name, commit messages since `main`, and that `feat`/`fix`/`refactor` branches have a fragment.
- `release [--version X.Y.Z] [--dry-run]`:
  1. require a clean `main` in sync with `origin`,
  2. compute the version (`git-cliff --bumped-version`) or take it from the argument,
  3. update `project(... VERSION ...)` in `CMakeLists.txt`,
  4. generate the changelog section: commits from git-cliff plus fragment descriptions grouped by type,
  5. remove consumed fragments, commit `chore(release): vX.Y.Z`, create an annotated tag,
  6. **never push**: print `git push --follow-tags` for the user to run.

## Stages

Each stage is one branch and one Pull Request.

| # | Branch | Scope | Version |
|---|---|---|---|
| 1 | `chore/repo-skeleton` | README, LICENSE, .gitignore, `docs/workflow.md`, ADR 0001, this roadmap | |
| 2 | `feat/cliff-config` | `cliff.toml` with a sample output | |
| 3 | `feat/release-command` | `dev.py release` with fragments and `--dry-run`, tests | |
| 4 | `feat/check-command` | `dev.py check`, `commit-msg` hook | |
| 5 | `ci/reusable-workflows` | `cmake-ci`, `pr-lint`, `release`, `self-ci` | |
| 6 | `feat/init-command` | `templates/`, `dev.py init` | **v1.0.0**, released with its own tooling |
| 7 | pilot in `smart-home-simulator` | `master` -> `main`, baseline tag `v0.1.0`, `dev.py init`, CI, then refactoring PRs | `v0.2.0` ... `v1.0.0` |

Existing commits in older projects do not follow Conventional Commits; git-cliff skips them, so changelogs start cleanly at the baseline tag.
