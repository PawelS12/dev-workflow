# Changelog

All changes to this project: one entry per merged Pull Request, grouped by type
([Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/)).
Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.2.0] - 2026-12-22

_1 pull request · 1 commit · 1 day (2026-12-22)_

### Features (feat)

- `cmake-ci.yml` has a `setup-command` input, like `build-test.yml`: a bash command run before CMake configures the project, e.g. to install libraries the project depends on (`sudo apt-get update && sudo apt-get install --yes libboost-dev`). Without it, a CMake project with dependencies missing on the GitHub runners could not use the shared workflow. ([#31](https://github.com/PawelS12/dev-workflow/pull/31), [88468f9](https://github.com/PawelS12/dev-workflow/commit/88468f92a026847aaaf77d96c8b6d84f6714045e))

## [1.1.0] - 2026-12-22

_3 pull requests · 3 commits · 3 days (2026-12-20 → 2026-12-22)_

### Features (feat)

- The workflow asks to keep the owner's catalog of repositories current: it is updated through its own Pull Request after a release and after a repository is created, renamed, or changes its description or visibility, and agents propose it. The `/dev-workflow:release` skill does it step by step when `../project-catalog/tools/catalog.py` exists: a `docs/update-<project>-vX.Y.Z` branch, `catalog.py update` and a Pull Request, with the user's approval. ([#28](https://github.com/PawelS12/dev-workflow/pull/28), [97d3704](https://github.com/PawelS12/dev-workflow/commit/97d37048a2ac58cb2d5d8ca320ab53cb86e21b86))

### Fixes (fix)

- `dev.py tag` prints a command that points the major tag (`v1`) at the release commit (`"vX.Y.Z^{}"`); before, it pointed at the release tag object, which made a tag of a tag. ([#26](https://github.com/PawelS12/dev-workflow/pull/26), [6befa50](https://github.com/PawelS12/dev-workflow/commit/6befa50938ba7d4eab718c0b860f09c2060a0364))
- `dev.py init` shows the version of the dev-workflow clone from its release tags (`v1.0.0-2-g6befa50`); before, the moving major tag made it `v1-2-g6befa50`. ([#29](https://github.com/PawelS12/dev-workflow/pull/29), [4214e55](https://github.com/PawelS12/dev-workflow/commit/4214e55dccfa7d3b59d67987002eea05f8f45e77))

## [1.0.0] - 2026-12-20

_2 pull requests · 3 commits · 1 day (2026-12-20)_

_Since the start: 17 pull requests · 34 commits · 6 days (2026-12-15 → 2026-12-20)_

### Features (feat)

- A Claude Code plugin with two skills that run dev-workflow step by step and ask before every push, tag, Pull Request and GitHub change. `/dev-workflow:release` previews the version, reviews the changelog for changes described only by a PR title, opens the release Pull Request, tags it after your merge and checks the GitHub Release. `/dev-workflow:adopt` sets a project up: `dev.py init`, `AGENTS.md` written from the code, existing files merged with the templates, `master` renamed, the baseline tag, the GitHub settings and the adoption Pull Request. Install it with `/plugin marketplace add PawelS12/dev-workflow` and `/plugin install dev-workflow@dev-workflow`; its version follows dev-workflow. ([#22](https://github.com/PawelS12/dev-workflow/pull/22), [22bd4c5](https://github.com/PawelS12/dev-workflow/commit/22bd4c5fcd547d5e9b32eb8bf04b7c744c3ac7d3))
- A major release (`X.0.0` from `1.0.0` on) adds a second statistics line to its changelog section: the pull requests, commits and days of the whole series it completes, since the previous major release or, for `1.0.0`, since the start. The entries still list only the changes since the previous tag. ([#24](https://github.com/PawelS12/dev-workflow/pull/24), [f20b24f](https://github.com/PawelS12/dev-workflow/commit/f20b24f3222e2f215168f5615d30de2621c757ea))

## [0.4.0] - 2026-12-20

_3 pull requests · 8 commits · 1 day (2026-12-20)_

### Features (feat)

- `dev.py init [PRESET]` sets a project up in one step: `AGENTS.md`, `CLAUDE.md`, `.dev-workflow/` with the version files of the language, the GitHub workflow callers, a Pull Request template, `.changes/unreleased/` and the commit hook. The preset is given (`init cpp`), detected from the project files, or `generic` when nothing matches; `init --list` shows them. Existing files are never overwritten: `init` shows how they differ from the template, warns about a `master` branch or a version that `release` cannot read, and prints the baseline tag and the GitHub settings to apply. `dev.py sync` refreshes the shared rules in `.dev-workflow/workflow.md` after the dev-workflow clone is updated. ([#19](https://github.com/PawelS12/dev-workflow/pull/19), [13bc9e2](https://github.com/PawelS12/dev-workflow/commit/13bc9e2e2f0a4d3dde21512ae60c25bcf1aca632))
- `dev.py github` applies the GitHub settings of the workflow through the GitHub CLI: merge commits only, titled after the Pull Request, deletion of merged branches and the ruleset `protect-main` (Pull Request required, no force push, no deletion), keeping rules the project already has. After CI has run on a Pull Request, `dev.py github --require-checks` makes its checks required. `dev.py init --github` applies the settings while setting a project up, and `--dry-run` shows the changes first. ([#20](https://github.com/PawelS12/dev-workflow/pull/20), [f094c55](https://github.com/PawelS12/dev-workflow/commit/f094c5564650e1f8001bc79788e7a8ad31fa382d))

### Documentation (docs)

- refresh the readme, ci docs and diagrams ([#18](https://github.com/PawelS12/dev-workflow/pull/18), [b2c305d](https://github.com/PawelS12/dev-workflow/commit/b2c305dcf866e34aea32ef672f9b16f6055350c7))

## [0.3.0] - 2026-12-20

_6 pull requests · 10 commits · 5 days (2026-12-15 → 2026-12-19)_

### Features (feat)

- The changelog lists every merged Pull Request of a version, including documentation, CI and housekeeping changes, in sections by type such as Features (feat) and Documentation (docs). Each entry links its Pull Request, and a line under the version heading shows the number of Pull Requests and commits and the days from the first to the last commit. Fragments still replace a PR title with a better description and are optional for types other than `feat` and `fix`. ([#14](https://github.com/PawelS12/dev-workflow/pull/14), [9dc4c02](https://github.com/PawelS12/dev-workflow/commit/9dc4c023d4cdfc4102af2b664c0b4ed3e7e3705b))
- Each changelog entry ends with links to its Pull Request and to the commit that brought it to `main`, e.g. `(#12, 1a2b3c4)`; a commit pushed directly gets its hash only. The links work in `CHANGELOG.md` on GitHub, where `#12` alone is not clickable, and on the GitHub Release page. ([#15](https://github.com/PawelS12/dev-workflow/pull/15), [0a155b1](https://github.com/PawelS12/dev-workflow/commit/0a155b19e41789caf22db47eb5571aa54939e1df))

### Documentation (docs)

- add architecture diagrams and readme badges ([#11](https://github.com/PawelS12/dev-workflow/pull/11), [85a1aae](https://github.com/PawelS12/dev-workflow/commit/85a1aae68db9626d6627691017a1c5800b78a0ce))
- plan claude code skills as a plugin in this repository ([#12](https://github.com/PawelS12/dev-workflow/pull/12), [d513813](https://github.com/PawelS12/dev-workflow/commit/d51381371da6067780f75724a7c5b640710995e8))
- record the decisions for stage 6 ([#13](https://github.com/PawelS12/dev-workflow/pull/13), [42fed8b](https://github.com/PawelS12/dev-workflow/commit/42fed8ba5bac1aafd20e06490292d0c8103aef18))
- regenerate the 0.1.0 and 0.2.0 changelog sections ([#16](https://github.com/PawelS12/dev-workflow/pull/16), [e8b921e](https://github.com/PawelS12/dev-workflow/commit/e8b921e60f3e3206e3c66291f6064404ef891824))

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
