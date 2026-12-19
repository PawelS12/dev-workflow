# Changelog

All changes to this project: one entry per merged Pull Request, grouped by type
([Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/)).
Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-15

_4 pull requests · 8 commits · 1 day (2026-12-15)_

### Features (feat)

- `dev.py check` validates a branch before its Pull Request: the branch name, every commit message since `main` (format, length, no merge or fix-up commits) and the changelog fragment required on `feat` and `fix` branches. `dev.py install-hook` adds a `commit-msg` hook that rejects badly formatted commit messages as they are written. ([#6](https://github.com/PawelS12/dev-workflow/pull/6), [4dd8b61](https://github.com/PawelS12/dev-workflow/commit/4dd8b61975034bcddf35bea8735c4c8eaa9e2116))
- Shared GitHub Actions workflows that projects call with one `uses:` line: `pr-lint.yml` runs `dev.py check` and validates the Pull Request title, `cmake-ci.yml` configures, builds and tests CMake projects on Ubuntu and Windows with an optional clang-format check, `build-test.yml` builds and tests any language with your own commands, and `release.yml` publishes the GitHub Release from the changelog section stored in the tag. All of them support git submodules. See `docs/ci.md`. ([#9](https://github.com/PawelS12/dev-workflow/pull/9), [44bb02b](https://github.com/PawelS12/dev-workflow/commit/44bb02bdc5933e93375fbd59b8fa4c95e1090034))

### CI (ci)

- add shared workflows and ci for this repository ([#7](https://github.com/PawelS12/dev-workflow/pull/7), [ce980ba](https://github.com/PawelS12/dev-workflow/commit/ce980bafa89c95cd6d92a9207e3a3a06c7279db8))

### Chores (chore)

- keep the changelog fragments directory ([#5](https://github.com/PawelS12/dev-workflow/pull/5), [0b0b91b](https://github.com/PawelS12/dev-workflow/commit/0b0b91bd63e7146be523bd745016a3126286bd6a))

## [0.1.0] - 2026-12-15

_2 pull requests · 5 commits · 1 day (2026-12-15)_

### Features (feat)

- `dev.py release` prepares a release branch: it computes the next version from commits and changelog fragments, updates the version files listed in `.dev-workflow/config.toml`, writes the new `CHANGELOG.md` section and removes the consumed fragments. After the release Pull Request is merged, `dev.py tag` creates the annotated tag with the changelog section as its message. No dependencies beyond Python 3.11. ([#3](https://github.com/PawelS12/dev-workflow/pull/3), [3fb83c7](https://github.com/PawelS12/dev-workflow/commit/3fb83c746da9ed789ef9679f43896c3bc5147521))

### Documentation (docs)

- switch pull requests to merge commits ([#2](https://github.com/PawelS12/dev-workflow/pull/2), [d97f982](https://github.com/PawelS12/dev-workflow/commit/d97f982affad8d7760ab5158aa85ace6ed554370))

### Chores (chore)

- initial commit ([b8feb31](https://github.com/PawelS12/dev-workflow/commit/b8feb31a6c8844cb3a2f334afa4488f671fbf30e))
- add repository skeleton and workflow design ([#1](https://github.com/PawelS12/dev-workflow/pull/1), [1b01583](https://github.com/PawelS12/dev-workflow/commit/1b015830bc3b2201669e322c6058bd2f9ebd5eba))
