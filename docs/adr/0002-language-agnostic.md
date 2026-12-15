# ADR 0002: Language-agnostic tooling with per-project configuration

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The first projects are C++ with CMake, but projects in other languages (Python, JavaScript, ...) will follow. Most of the workflow does not depend on the language: branch and commit rules, fragments, changelog, tags and GitHub Releases. Only two things do: where a project stores its version number, and how it is built and tested.

## Decision

- Each project has a directory `.dev-workflow/`:
  - `config.toml`: owned by the project; describes the version files and anything else that differs between projects,
  - `workflow.md`: managed copy of [docs/workflow.md](../workflow.md), refreshed by `dev.py sync`.
- Version files are described by a path and a regular expression whose first group is the version:

  ```toml
  [[version_file]]
  path = "CMakeLists.txt"
  pattern = 'project\(\s*\w+\s+VERSION\s+(\d+\.\d+\.\d+)'
  ```

  An optional `date_pattern` updates a release date next to the version, e.g. in the version line of `README.md`:

  ```toml
  [[version_file]]
  path = "README.md"
  pattern = '\*\*Version:\*\* (\d+\.\d+\.\d+)'
  date_pattern = '\*\*Version:\*\* \d+\.\d+\.\d+ \((\d{4}-\d{2}-\d{2})\)'
  ```

  A project without a version in its files has no such entry; the tag is then the only source of the version.
- `dev.py init` detects the project type (`CMakeLists.txt`, `pyproject.toml`, `package.json`, ...) and writes a matching `config.toml`.
- CI has two layers:
  - `build-test.yml`: generic; takes `build-command`, `test-command`, operating systems and `submodules` as inputs. Works for any language.
  - Language presets (`cmake-ci.yml` first, `python-ci.yml` and others when needed) that set up the toolchain and call the same steps.
- `pr-lint.yml` and `release.yml` are shared by all languages.

## Consequences

- `dev.py` contains no language-specific logic apart from the detection in `init`.
- Adding a language means adding a preset workflow and a detection rule, not changing the release tool.
- A project with an unusual build uses `build-test.yml` directly.
