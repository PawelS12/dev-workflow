---
type: feat
---
`dev.py init [PRESET]` sets a project up in one step: `AGENTS.md`, `CLAUDE.md`, `.dev-workflow/` with the version files of the language, the GitHub workflow callers, a Pull Request template, `.changes/unreleased/` and the commit hook. The preset is given (`init cpp`), detected from the project files, or `generic` when nothing matches; `init --list` shows them. Existing files are never overwritten: `init` shows how they differ from the template, warns about a `master` branch or a version that `release` cannot read, and prints the baseline tag and the GitHub settings to apply. `dev.py sync` refreshes the shared rules in `.dev-workflow/workflow.md` after the dev-workflow clone is updated.
