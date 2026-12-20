# Roadmap

## Responsibilities

| Where | What | Why |
|---|---|---|
| Local, `dev.py release` | compute the version, bump version files, add the `CHANGELOG.md` section, commit `chore(release): vX.Y.Z` on a release branch | the release lands through a normal Pull Request; nothing bypasses the protected `main` ([ADR 0006](adr/0006-release-through-pull-request.md)) |
| Local, `dev.py tag` | after the release PR is merged: annotated tag `vX.Y.Z` on the merge commit | the tag always points to a commit on `main` |
| GitHub Actions, tag `v*` pushed | build and test, create the GitHub Release with notes from the changelog | a release is published only if the build passes |
| GitHub Actions, every PR | build, tests, formatting check, branch name, PR title and fragment check | enforces [workflow.md](workflow.md) automatically |

## Target layout

```
dev-workflow/
├── AGENTS.md, CLAUDE.md          # agent instructions for this repository (ADR 0004)
├── tools/dev.py                  # CLI: init | sync | check | commit-msg | install-hook | release | tag
├── templates/                    # copied into a project by `dev.py init`
│   ├── common/                   # the same for every language
│   ├── README.md                 # template format, how to add a preset (ADR 0009)
│   ├── common/                   # the same for every language
│   │   ├── AGENTS.md, CLAUDE.md, README.md  # owned by the project after init
│   │   ├── .github/pull_request_template.md
│   │   ├── .github/workflows/{pr-lint,release}.yml  # thin callers; release.yml calls the project's ci.yml
│   │   ├── .changes/unreleased/.gitkeep
│   │   ├── docs/adr/0000-template.md, docs/architecture.md
│   │   └── dot-editorconfig, dot-gitattributes      # installed as .editorconfig, .gitattributes
│   └── presets/<name>/           # one directory per language (cpp), plus generic
│       ├── preset.toml           # description, detection (e.g. CMakeLists.txt), commands for AGENTS.md, notes
│       ├── .dev-workflow/config.toml  # version files of the language (ADR 0002)
│       ├── .github/workflows/ci.yml   # cmake-ci.yml for cpp, build-test.yml with placeholder commands for generic
│       └── dot-gitignore, dot-clang-format (cpp)
├── .github/workflows/            # reusable workflows (on: workflow_call)
│   ├── build-test.yml            # generic: build-command, test-command, os, submodules
│   ├── cmake-ci.yml              # preset: CMake configure, build, ctest; clang-format check
│   ├── pr-lint.yml               # branch name, PR title, every commit message, fragment present
│   ├── release.yml               # build, test, notes from CHANGELOG.md, GitHub Release
│   ├── self-ci.yml               # CI of this repository: dev.py tests, the workflows above on a fixture
│   └── self-release.yml          # release of this repository: self-ci, then release.yml
├── .claude-plugin/marketplace.json  # this repository as a plugin marketplace
├── claude-plugin/                # Claude Code plugin: skills release, adopt (ADR 0007)
├── tests/                        # tests of dev.py; fixtures/ holds a minimal CMake project for CI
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

- `init [PRESET] [--list] [--dry-run]`: choose the language preset (given, or detected from files such as `CMakeLists.txt`; a given preset wins, with a warning if the files suggest another), copy `common/` and the preset (never overwrite, show differences), install `.dev-workflow/workflow.md`, run `install-hook`, create `.changes/unreleased/`. If no preset is given or detected, it uses `generic` and prints what to fill in (build and test commands, version files) and that a preset for the language is the better choice. `--list` prints the presets.
- `sync [--check]`: refresh the managed files (`.dev-workflow/workflow.md`) to the version of the local clone; show what changed. `--check` only reports and exits with 1 when out of date.
- `check [--base REF] [--branch NAME]`: validate the branch name, every commit since `main` (format, length, no merge or fix-up commits), that `feat`/`fix` branches add a fragment and that all fragments parse; later also that managed files are up to date.
- `commit-msg FILE`: validate one commit message; called by the hook.
- `install-hook [--force]`: write `.git/hooks/commit-msg`, which calls `commit-msg` with the absolute paths of the current Python and `dev.py`; never replaces a foreign hook without `--force`.
- `release [--version X.Y.Z] [--dry-run]`:
  1. require a clean `main` (submodules included) in sync with `origin`,
  2. compute the version from commits and fragments since the last tag ([ADR 0003](adr/0003-changelog-from-fragments.md)), or take it from the argument,
  3. create the branch `chore/release-vX.Y.Z`,
  4. update the version files listed in `.dev-workflow/config.toml` (including the version badge in `README.md`),
  5. generate the changelog section `## [X.Y.Z] - YYYY-MM-DD` with the statistics line and one entry per merged Pull Request, grouped by type; fragments replace PR titles ([ADR 0008](adr/0008-changelog-lists-every-pull-request.md)),
  6. remove consumed fragments and commit `chore(release): vX.Y.Z`,
  7. **never push**: print the commands to push the branch and open the Pull Request.
- `github [--require-checks [--pr N]] [--dry-run]`: through `gh`, merge commits only titled after the Pull Request, deletion of merged branches and the ruleset `protect-<branch>` for the default branch, keeping the project's other rules; with `--require-checks` the checks that ran on the newest Pull Request become required ([ADR 0010](adr/0010-github-settings-through-gh.md)).
- `tag`: on an up-to-date `main` after the release PR is merged, create the annotated tag for the newest `CHANGELOG.md` section on the merge commit, with that section as the message; print `git push origin vX.Y.Z`.

## Releasing `dev-workflow` itself

Projects pin the moving major tag (`v1`). After `dev.py tag` creates `vX.Y.Z` in this repository, it also prints the commands that move the major tag (`[release] major_tag = true` in `.dev-workflow/config.toml`):

```bash
git push origin vX.Y.Z
git tag -f -a v1 -m "v1 -> vX.Y.Z" "vX.Y.Z^{}"
git push -f origin v1
```

## Stages

Each stage is one branch and one Pull Request.

| # | Branch | Scope | Version |
|---|---|---|---|
| 1 | `chore/repo-skeleton` | README, LICENSE, .gitignore, .gitattributes, `docs/workflow.md`, ADRs 0001-0004, `AGENTS.md`, `CLAUDE.md`, this roadmap | |
| 2 | `docs/merge-strategy` | merge commits instead of squash (ADR 0005) | |
| 3 | `feat/release-command` | `dev.py release` and `dev.py tag`: version from commits and fragments, config, version files, changelog, `--dry-run`, tests; no git-cliff (ADR 0003, 0006) | |
| 4 | `feat/check-command` | `dev.py check`, `commit-msg`, `install-hook` | |
| 5 | `ci/reusable-workflows` | `build-test`, `cmake-ci`, `pr-lint`, `release`, `self-ci`, `self-release`, [docs/ci.md](ci.md) | |
| 6 | `feat/init-command` | `templates/common/` (including `docs/architecture.md` with diagram placeholders) and the presets `cpp` and `generic`, `dev.py init`, `dev.py sync` ([ADR 0009](adr/0009-project-templates-and-presets.md)) | |
| 6a | `feat/github-settings` | `dev.py init --github` and `dev.py github --require-checks`: repository settings and the `main` ruleset through `gh` | |
| 6b | `feat/claude-skills` | Claude Code plugin with the skills `release` and `adopt` on top of `dev.py` (ADR 0007) | **v1.0.0**, released with its own tooling, then the moving tag `v1`; drop the "work in progress" status note from `README.md` |
| 7 | pilot in `smart-home-simulator` | through the `adopt` skill: `master` -> `main`, baseline tag `v0.1.0`, `dev.py init`, CI, then refactoring PRs | `v0.2.0` ... `v1.0.0` |
| later | `feat/<language>-preset`, e.g. `feat/typescript-preset` | a preset for a new language, added before the first project in that language is created | MINOR |
| later | `docs/interactive-guide` | `docs/index.html`: self-contained interactive guide (clickable flow, commit graph, version calculator, commit message validator); rules embedded as JSON and tested against `dev.py`; can be served by GitHub Pages | |

Decisions for stage 6 (2026-12-19; language presets 2026-12-20). `dev.py` changes nothing outside the repository files without an explicit decision of the user:

- **GitHub settings:** `dev.py init --github` configures, through `gh`, merge commits only with the PR title as the merge commit title, deletion of merged branches and the `main` ruleset (PR required, no force push, no deletion). Required status checks can only be chosen after CI has run once, so a separate `dev.py github --require-checks` adds them after the first Pull Request. Without `--github`, `init` prints the steps.
- **Projects on `master`:** `init` warns and prints the commands to rename the branch (`git branch -m`, push, `gh repo edit --default-branch main`, delete `master` on the remote); it never renames it itself.
- **Baseline tag:** `init` reads the current version from the version files and prints `git tag -a vX.Y.Z` and `git push origin vX.Y.Z` for the current `main`. The tag goes on `main` before the adoption PR is merged, so the first release counts only the commits after it.
- **Language presets:** `dev.py init [PRESET]`, e.g. `init cpp`; without the word the preset is detected from the project files. If nothing is detected, `generic` is the default: the common files, `build-test.yml` with placeholder commands and the version only in the README badge. Stage 6 ships `cpp` (CMake, clang-format) and `generic`. Before the first project in a new language, a preset for it is added to `dev-workflow` and released, then the project is created with it; `generic` is the fallback, not the plan.

Existing commits in older projects do not follow Conventional Commits; only commits after the baseline tag count for the version bump, and the changelog starts with the first Pull Request after it.
