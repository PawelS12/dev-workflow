---
type: feat
---
Shared GitHub Actions workflows that projects call with one `uses:` line: `pr-lint.yml` runs `dev.py check` and validates the Pull Request title, `cmake-ci.yml` configures, builds and tests CMake projects on Ubuntu and Windows with an optional clang-format check, `build-test.yml` builds and tests any language with your own commands, and `release.yml` publishes the GitHub Release from the changelog section stored in the tag. All of them support git submodules. See `docs/ci.md`.
