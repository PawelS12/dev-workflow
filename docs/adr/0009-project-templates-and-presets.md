# ADR 0009: Project templates in language presets; owned and managed files

- **Status:** Accepted
- **Date:** 2026-12-20

## Context

Setting a project up for dev-workflow means the same files every time: `AGENTS.md`, `CLAUDE.md`, `.dev-workflow/`, workflow callers, `.changes/unreleased/`, the hook. Some of them depend on the language (version files, the CI workflow, `.gitignore`, `.clang-format`), most do not. Projects that already exist have their own `README.md`, `.gitignore` or `AGENTS.md`, which a tool must not destroy. The shared rules, on the other hand, must stay identical to `docs/workflow.md` of dev-workflow.

## Decision

- `templates/common/` holds the files for every project; `templates/presets/<name>/` holds the files of one language and replaces common files with the same path. A preset describes itself in `preset.toml`: description, files that detect it, build and test commands for `AGENTS.md`, notes printed when a file is created.
- `dev.py init [PRESET]` uses the given preset, otherwise the one detected from the project files, otherwise `generic`. A given preset wins over detection, with a warning. Stage 6 ships `cpp` (CMake, clang-format) and `generic`; a new language gets its preset in dev-workflow before its first project.
- **Owned files**: everything `init` creates belongs to the project. `init` never overwrites an existing file; it shows how it differs from the template. **Managed file**: only `.dev-workflow/workflow.md`, a copy of `docs/workflow.md` that `init` and `sync` overwrite and that the project does not edit.
- Templates use `{{name}}` variables (project name, version, dev-workflow ref, path to `dev.py`, build and test commands); GitHub expressions `${{ ... }}` are left alone and an unknown variable is an error. Files that would act on this repository (`.gitignore`, `.gitattributes`, `.editorconfig`, `.clang-format`) are stored with a `dot-` prefix instead of the dot.
- The workflow callers pin the version of the clone that runs `init`: the major tag (`v1`) from 1.0.0, the exact tag before (`v0.3.0`), because `v1` does not exist yet. `pr-lint.yml` gets the same ref as `dev-workflow-ref`. `release.yml` calls the project's own `ci.yml`, so the build commands are written once.
- `init` changes only the working tree and the hook: it never commits, renames `master`, tags or changes GitHub settings. It prints the commands for those steps (stage 6 decisions in the [roadmap](../roadmap.md)).

## Consequences

- Setting a project up is one command and can be repeated: a second run creates only what is missing and shows the differences.
- A template change reaches existing projects only through `sync` (the managed file) or by hand (owned files): projects keep control over their own files.
- Adding a language is a directory under `templates/presets/` with no change to `dev.py`; it is a `feat` with a changelog fragment.
