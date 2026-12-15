# Workflow

The conventions every project using `dev-workflow` follows.

## Branches

- `main` is protected: changes land only through Pull Requests with passing CI.
- Branch name: `<type>/<short-description>` in kebab-case, e.g. `feat/json-house-config`, `fix/pub-data-race`.
- One branch = one coherent change.
- Pull Requests are **squash-merged**; the PR title becomes the commit on `main`, so it must follow the commit format.

## Types

| Type | Use for |
|---|---|
| `feat` | a new feature |
| `fix` | a bug fix |
| `refactor` | code restructuring without behaviour change |
| `docs` | documentation only |
| `test` | adding or improving tests |
| `ci` | CI/CD, GitHub Actions, build and release scripts |
| `chore` | everything else: configuration, dependencies, housekeeping |

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):

```
<type>[(<scope>)][!]: <description>

[optional body: why the change was made]

[optional footer, e.g. BREAKING CHANGE: ...]
```

- English, imperative mood, lowercase, no trailing period, at most 72 characters.
- Examples: `feat: load house layout from JSON`, `fix(pub): guard tap state with a mutex`.
- `!` or a `BREAKING CHANGE:` footer marks an incompatible change.

## Changelog fragments

A branch with a user-visible change (`feat`, `fix`, `refactor`) adds a fragment:

```
.changes/unreleased/<branch-name-with-slash-replaced-by-dash>.md
```

```markdown
---
type: feat
---
What changed and why, written for someone reading the changelog.
```

Small changes (`chore`, typo-level `docs`) do not need a fragment.

## Changelog and versions

- `CHANGELOG.md` lives in the repository root and follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
- It is **generated at release time** from commits and fragments. Do not edit it by hand on feature branches.
- Versions follow [Semantic Versioning](https://semver.org/): annotated tags `vX.Y.Z`.
  - `fix` bumps PATCH, `feat` bumps MINOR, a breaking change bumps MAJOR (MINOR while in `0.x`).
  - `0.x.y` during heavy changes, `1.0.0` once the project is stable.
- The version in project files (e.g. `project(... VERSION X.Y.Z)` in CMake) is kept in sync by the release tool.

## Repository layout

- The directory structure follows the conventions of the project's language and ecosystem.
- Root: `README.md` (what it does, sample output, how to build, run and test), `CHANGELOG.md`, `LICENSE`.
- Other documentation in `docs/` as Markdown, e.g. `docs/architecture.md`.
- Significant design decisions: `docs/adr/NNNN-title.md` (context, decision, consequences).
- Never committed: binaries (`*.exe`, `*.o`, `*.dll`), build directories, IDE settings (`.vscode/`), generated output (except deliberate examples, e.g. `docs/examples/`), secrets.
