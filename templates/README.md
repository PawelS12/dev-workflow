# Templates

Files that `dev.py init` copies into a project ([ADR 0009](../docs/adr/0009-project-templates-and-presets.md)). This file is not copied.

- `common/`: the same for every project.
- `presets/<name>/`: one directory per language; its files are added to `common/` and replace a common file with the same path. `generic` is the fallback when no other preset matches.

## Preset

Each preset has a `preset.toml`:

```toml
description = "C++ with CMake: ..."          # shown by `dev.py init --list`
detect = ["CMakeLists.txt"]                  # files that select the preset when none is given
build_command = "cmake -S . -B build && cmake --build build"   # written into AGENTS.md
test_command = "ctest --test-dir build --output-on-failure"

[notes]                                      # printed when init creates the file
".clang-format" = "CI now checks the formatting ..."
```

A preset provides at least `.dev-workflow/config.toml` (the version files of the language) and `.github/workflows/ci.yml`, which `release.yml` from `common/` calls before publishing.

## File names and variables

- A name starting with `dot-` is installed with a leading dot (`dot-gitignore` becomes `.gitignore`), so that these files do not act on this repository.
- `{{name}}` is replaced when the file is copied: `project` (directory name), `version` (current version of the project, or 0.0.0), `ref` (the dev-workflow ref the workflows pin: `v1` from 1.0.0, the exact tag before), `dev_py` (path to `dev.py` as seen from the project), `build_command`, `test_command`, `preset`. GitHub expressions `${{ ... }}` are left alone; an unknown variable is an error.

## Owned and managed files

Everything here belongs to the project once it is created: `init` never overwrites an existing file and shows how it differs from the template. The only managed file is `.dev-workflow/workflow.md`, a copy of [docs/workflow.md](../docs/workflow.md) that `init` and `sync` overwrite.

Changes to the templates are what projects get from `init`: they are `feat` or `fix` with a changelog fragment.
