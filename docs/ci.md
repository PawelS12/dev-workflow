# Shared CI workflows

Reusable GitHub Actions workflows in [.github/workflows/](../.github/workflows/). A project calls them from thin workflow files of its own, which `dev.py init` creates from the [templates](../templates/). Pin the major tag (`@v1`) to receive compatible fixes automatically ([ADR 0001](adr/0001-no-submodules.md)).

## Before v1

The major tag `v1` is created with release 1.0.0 ([roadmap](roadmap.md)). Until then pin an exact version in every `uses:` line, e.g. `@v0.3.0`, and pass the same ref to `pr-lint.yml`, whose `dev-workflow-ref` defaults to `v1`. `dev.py init` does this for you, with the version of your clone:

```yaml
  pr-lint:
    uses: PawelS12/dev-workflow/.github/workflows/pr-lint.yml@v0.3.0
    with:
      dev-workflow-ref: v0.3.0
```

## Workflows

| Workflow | Runs | Purpose |
|---|---|---|
| `pr-lint.yml` | Pull Requests | `dev.py check` on the PR branch (branch name, every commit, changelog fragment) and the PR title |
| `cmake-ci.yml` | PRs, pushes, tags | CMake configure, build and `ctest` on several systems; clang-format check when the project has `.clang-format` |
| `build-test.yml` | PRs, pushes, tags | generic build and test with your own commands, for any language |
| `release.yml` | tags `vX.Y.Z` | GitHub Release with the changelog section stored in the annotated tag by `dev.py tag` |

## Callers in a project

`dev.py init` creates three callers (shown here with `@v1`):

`.github/workflows/pr-lint.yml`: branch, commits, fragment and title of every Pull Request, again when the title is edited:

```yaml
name: pr-lint
on:
  pull_request:
    types: [opened, synchronize, reopened, edited]
permissions:
  contents: read
jobs:
  pr-lint:
    uses: PawelS12/dev-workflow/.github/workflows/pr-lint.yml@v1
    with:
      dev-workflow-ref: v1
```

`.github/workflows/ci.yml`, from the language preset: build and test every Pull Request and every push to `main`; `release.yml` calls it too:

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]
  workflow_call:
permissions:
  contents: read
jobs:
  build:
    uses: PawelS12/dev-workflow/.github/workflows/cmake-ci.yml@v1
```

`.github/workflows/release.yml`: on a release tag, run the project's CI again, then publish:

```yaml
name: release
on:
  push:
    tags: ["v[0-9]+.[0-9]+.[0-9]+"]
permissions:
  contents: write
jobs:
  ci:
    uses: ./.github/workflows/ci.yml
  release:
    needs: ci
    uses: PawelS12/dev-workflow/.github/workflows/release.yml@v1
```

For a language without a preset (`generic`), `ci.yml` calls `build-test.yml` with your own commands, e.g. for Python:

```yaml
  build:
    uses: PawelS12/dev-workflow/.github/workflows/build-test.yml@v1
    with:
      os: '["ubuntu-latest", "windows-latest"]'
      setup-command: pip install -e .[test]
      test-command: pytest
```

## Inputs

### `pr-lint.yml`

| Input | Default | Meaning |
|---|---|---|
| `dev-workflow-ref` | `v1` | ref of `dev-workflow` whose `dev.py` runs; keep it equal to the ref in `uses:` |

A reusable workflow cannot see the ref it was called with, so `pr-lint.yml` checks out `dev-workflow` again at `dev-workflow-ref`. Change both refs together.

### `cmake-ci.yml`

| Input | Default | Meaning |
|---|---|---|
| `os` | `["ubuntu-latest", "windows-latest"]` | JSON list of runners |
| `submodules` | `recursive` | `false`, `true` or `recursive`, passed to `actions/checkout` |
| `working-directory` | `.` | directory with the top-level `CMakeLists.txt` |
| `setup-command` | | bash command run before configuring, e.g. to install dependencies; an empty one is skipped |
| `build-type` | `Release` | `CMAKE_BUILD_TYPE` and the configuration of multi-config generators |
| `cmake-args` | | extra arguments for `cmake -S . -B build` |
| `clang-format` | `true` | check formatting of tracked C/C++ files when `.clang-format` exists |

`setup-command` runs on every runner in `os`. A dependency that differs between systems can be installed per system with `$RUNNER_OS`:

```yaml
    with:
      setup-command: |
        if [ "$RUNNER_OS" = Linux ]; then sudo apt-get update && sudo apt-get install --yes libboost-dev; fi
```

### `build-test.yml`

| Input | Default | Meaning |
|---|---|---|
| `os` | `["ubuntu-latest"]` | JSON list of runners |
| `submodules` | `recursive` | passed to `actions/checkout` |
| `working-directory` | `.` | directory the commands run in |
| `setup-command`, `build-command`, `test-command` | | bash commands; an empty one is skipped |

### `release.yml`

| Input | Default | Meaning |
|---|---|---|
| `branch` | `main` | the tag must point to a commit on this branch |

The caller needs `permissions: contents: write`. The workflow refuses lightweight tags and tags that are not on `branch`.

## Required checks

Required checks can only be chosen after CI has run once. When it has finished on a Pull Request, run `python ../dev-workflow/tools/dev.py github --require-checks`: it adds every check that ran on the newest Pull Request (`--pr N` for another one), e.g. `pr-lint / branch, commits, fragment, title` and `build / build and test (ubuntu-latest)`, to the `protect-main` ruleset and requires the branch to be up to date with `main`. Then a Pull Request cannot be merged while CI fails. Run it again after adding or renaming jobs.

By hand: *Settings → Rules → Rulesets → protect-main → Require status checks to pass*.
