# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-15

### Added

- `dev.py check` validates a branch before its Pull Request: the branch name, every commit message since `main` (format, length, no merge or fix-up commits) and the changelog fragment required on `feat` and `fix` branches. `dev.py install-hook` adds a `commit-msg` hook that rejects badly formatted commit messages as they are written.
- Shared GitHub Actions workflows that projects call with one `uses:` line: `pr-lint.yml` runs `dev.py check` and validates the Pull Request title, `cmake-ci.yml` configures, builds and tests CMake projects on Ubuntu and Windows with an optional clang-format check, `build-test.yml` builds and tests any language with your own commands, and `release.yml` publishes the GitHub Release from the changelog section stored in the tag. All of them support git submodules. See `docs/ci.md`.

## [0.1.0] - 2026-12-15

### Added

- `dev.py release` prepares a release branch: it computes the next version from commits and changelog fragments, updates the version files listed in `.dev-workflow/config.toml`, writes the new `CHANGELOG.md` section and removes the consumed fragments. After the release Pull Request is merged, `dev.py tag` creates the annotated tag with the changelog section as its message. No dependencies beyond Python 3.11.
