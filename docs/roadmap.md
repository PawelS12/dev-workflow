# Roadmap

## Responsibilities

| Where | What | Why |
|---|---|---|
| Local, `dev.py release` | bump version files, generate `CHANGELOG.md` from fragments, commit `chore(release): vX.Y.Z`, create an annotated tag | the changelog lands through a normal commit; CI never pushes to the protected `main` |
| GitHub Actions, tag `v*` pushed | build and test, create the GitHub Release with notes from the changelog | a release is published only if the build passes |
| GitHub Actions, every PR | build, tests, formatting check, branch name, PR title and fragment check | enforces [workflow.md](workflow.md) automatically |

## Target layout

```
dev-workflow/
├── AGENTS.md, CLAUDE.md          # agent instructions for this repository (ADR 0004)
├── cliff.toml                    # git-cliff config used for the version bump (ADR 0003)
├── tools/dev.py                  # CLI: init | sync | check | release (Python standard library only)
├── templates/                    # copied into a project by `dev.py init`
│   ├── AGENTS.md, CLAUDE.md      # owned by the project after init
│   ├── .dev-workflow/config.toml # per language: version files (ADR 0002)
│   ├── .github/pull_request_template.md
│   ├── .github/workflows/{ci,pr-lint,release}.yml   # thin callers of the reusable workflows
│   ├── .changes/unreleased/.gitkeep
│   ├── docs/adr/0000-template.md
│   └── .editorconfig, .gitattributes, .gitignore, .clang-format (C++)
├── hooks/commit-msg              # optional local commit message validation
├── .github/workflows/            # reusable workflows (on: workflow_call)
│   ├── build-test.yml            # generic: build-command, test-command, os, submodules
│   ├── cmake-ci.yml              # preset: CMake configure, build, ctest; clang-format check
│   ├── pr-lint.yml               # branch name, PR title, every commit message, fragment present
│   ├── release.yml               # build, test, notes from CHANGELOG.md, GitHub Release
│   └── self-ci.yml               # tests of this repository
├── tests/                        # unit tests of dev.py
└── docs/
    └── workflow.md               # installed in projects as .dev-workflow/workflow.md
```

A project using `dev-workflow`:

```
<project>/
├── AGENTS.md                     # project instructions, path to the dev-workflow clone, test command,
│                                 # and "Follow @.dev-workflow/workflow.md"
├── CLAUDE.md                     # @AGENTS.md
├── .dev-workflow/
│   ├── config.toml               # owned by the project
│   └── workflow.md               # managed, refreshed by `dev.py sync`
├── .changes/unreleased/
└── .github/workflows/            # ci.yml, pr-lint.yml, release.yml calling dev-workflow@v1
```

## `dev.py`

- `init`: detect the project type, copy templates (never overwrite, show differences), install `.dev-workflow/workflow.md` and the `commit-msg` hook, create `.changes/unreleased/`.
- `sync`: refresh the managed files (`.dev-workflow/workflow.md`) to the version of the local clone; show what changed.
- `check`: validate the current branch name, commit messages since `main`, that `feat`/`fix` branches have a fragment, and that managed files are up to date.
- `release [--version X.Y.Z] [--dry-run]`:
  1. require a clean `main` (submodules included) in sync with `origin`,
  2. compute the version from commits since the last tag, or take it from the argument,
  3. update the version files listed in `.dev-workflow/config.toml` (including the version line in `README.md`, with the release date),
  4. generate the changelog section `## [X.Y.Z] - YYYY-MM-DD` from the fragments, grouped by type,
  5. remove consumed fragments, commit `chore(release): vX.Y.Z`, create an annotated tag,
  6. **never push**: print `git push --follow-tags` for the user to run.

## Releasing `dev-workflow` itself

Projects pin the moving major tag (`v1`). After `dev.py release` creates `vX.Y.Z` in this repository, it also prints the commands that move the major tag; the user runs them:

```bash
git push --follow-tags
git tag -f -a v1 -m "v1 -> vX.Y.Z" vX.Y.Z
git push -f origin v1
```

## Stages

Each stage is one branch and one Pull Request.

| # | Branch | Scope | Version |
|---|---|---|---|
| 1 | `chore/repo-skeleton` | README, LICENSE, .gitignore, .gitattributes, `docs/workflow.md`, ADRs 0001-0004, `AGENTS.md`, `CLAUDE.md`, this roadmap | |
| 2 | `feat/cliff-config` | `cliff.toml` for the version bump, with sample output | |
| 3 | `feat/release-command` | `dev.py release`: config, version files, fragments, `--dry-run`, tests | |
| 4 | `feat/check-command` | `dev.py check`, `commit-msg` hook | |
| 5 | `ci/reusable-workflows` | `build-test`, `cmake-ci`, `pr-lint`, `release`, `self-ci` | |
| 6 | `feat/init-command` | `templates/`, `dev.py init`, `dev.py sync`; version line in this `README.md` replaces the status note | **v1.0.0**, released with its own tooling |
| 7 | pilot in `smart-home-simulator` | `master` -> `main`, baseline tag `v0.1.0`, `dev.py init`, CI, then refactoring PRs | `v0.2.0` ... `v1.0.0` |
| later | `feat/python-preset`, ... | presets and `init` detection for other languages | MINOR |

Existing commits in older projects do not follow Conventional Commits; only commits after the baseline tag count for the version bump, and the changelog starts with the first fragments.
