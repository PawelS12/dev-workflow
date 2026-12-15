# Workflow

The conventions every project using `dev-workflow` follows. This file is written for both people and AI agents.

In a project it is installed as `.dev-workflow/workflow.md` by `dev.py init` and refreshed by `dev.py sync`. Do not edit that copy; change the source in `dev-workflow` instead.

## Branches

- `main` is protected: changes land only through Pull Requests with passing CI.
- Branch name: `<type>/<short-description>` in kebab-case, e.g. `feat/json-house-config`, `fix/pub-data-race`.
- One branch = one coherent change.
- Pull Requests are merged with a **merge commit** ([ADR 0005](https://github.com/PawelS12/dev-workflow/blob/main/docs/adr/0005-merge-commits.md)): every commit of the branch lands on `main` unchanged, joined by a merge commit titled after the PR. Every commit and the PR title must follow the commit format.
- Before opening a PR, clean up the branch history: fold fix-ups ("fix typo", "wip") into the commits they correct, so each remaining commit is one logical change.
- Keep the branch up to date by rebasing on `main`, not by merging `main` into it.

## Types

| Type | Use for | Changelog section |
|---|---|---|
| `feat` | a new feature | Added |
| `fix` | a bug fix | Fixed |
| `refactor` | code restructuring without behaviour change | Changed |
| `perf` | a performance improvement | Changed |
| `docs` | documentation only | |
| `test` | adding or improving tests | |
| `ci` | CI/CD, GitHub Actions, build and release scripts | |
| `chore` | everything else: configuration, dependencies, housekeeping | |

Choose the type by who notices the change, not by which files it touches. A change that users of the project notice is `feat` or `fix`, even when it is in CI files, scripts or documentation; `ci`, `docs` and `chore` are for changes that only the maintainers notice.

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
- One commit = one logical change. The body explains *why* when it is not obvious.
- No AI attribution in commits: no `Co-Authored-By:` trailers for AI tools.
- A Pull Request description written by an AI agent ends with one line naming the tool, e.g. `🤖 Generated with [Claude Code](https://claude.com/claude-code)`.

## Changelog fragments

The changelog is written from fragments, not from commit titles ([ADR 0003](https://github.com/PawelS12/dev-workflow/blob/main/docs/adr/0003-changelog-from-fragments.md)). A branch whose change matters to users of the project adds one:

```
.changes/unreleased/<branch-name-with-slash-replaced-by-dash>.md
```

```markdown
---
type: feat
---
What changed and why, written for someone reading the changelog.
```

- Required for `feat` and `fix`. Recommended for `refactor` and `perf` when the change is noticeable (behaviour, build, dependencies, API); otherwise skip it.
- Not needed for `docs`, `test`, `ci`, `chore`.
- An incompatible change adds `breaking: true` to the front matter and says what users must do.
- One branch may add several fragments if it makes several distinct changes.

## Changelog and versions

- `CHANGELOG.md` lives in the repository root and follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
- It is **generated at release time** by `dev.py release`. Do not edit it by hand on feature branches.
- Each release section has the version and the release date (ISO 8601), newest first:

  ```markdown
  ## [1.2.0] - 2026-12-15
  ### Added
  - The house layout can be loaded from a JSON file.
  ```

- `README.md` starts with a static badge of the version it describes, linked to the changelog and updated by the release tool like any other version file. A static badge shows the right version also on old tags, unlike a badge that asks GitHub for the newest release:

  ```markdown
  [![version](https://img.shields.io/badge/version-1.2.0-blue)](CHANGELOG.md)
  ```
- Versions follow [Semantic Versioning](https://semver.org/): annotated tags `vX.Y.Z`.
  - `fix` bumps PATCH, `feat` bumps MINOR, a breaking change bumps MAJOR (MINOR while in `0.x`).
  - `0.x.y` during heavy changes, `1.0.0` once the project is stable.
- Version numbers in project files (`CMakeLists.txt`, `pyproject.toml`, `package.json`, ...) are updated by the release tool, as configured in `.dev-workflow/config.toml`. Do not change them by hand.
- A release goes through a Pull Request like any other change ([ADR 0006](https://github.com/PawelS12/dev-workflow/blob/main/docs/adr/0006-release-through-pull-request.md)):
  1. `dev.py release` on an up-to-date `main` creates the branch `chore/release-vX.Y.Z` with the version files, the changelog section and the removed fragments; it is merged through a PR titled `chore(release): vX.Y.Z`,
  2. `dev.py tag` on `main` after the merge creates the annotated tag `vX.Y.Z`; pushing the tag lets CI build, test and publish the GitHub Release.

## Repository layout

- The directory structure follows the conventions of the project's language and ecosystem.
- Root: `README.md` (what it does, sample output, how to build, run and test), `CHANGELOG.md`, `LICENSE`, `AGENTS.md`, `CLAUDE.md`.
- Other documentation in `docs/` as Markdown, e.g. `docs/architecture.md`.
- Significant design decisions: `docs/adr/NNNN-title.md` (context, decision, consequences).
- Never committed: binaries (`*.exe`, `*.o`, `*.dll`), build directories, IDE settings (`.vscode/`), generated output (except deliberate examples, e.g. `docs/examples/`), secrets.
- Git submodules are allowed for project dependencies; CI checks them out recursively.

## Secrets

- Never commit passwords, tokens, API keys, private keys, certificates, `.env` files, credentials or personal data.
- Code reads secrets from environment variables or configuration outside the repository.
- A secret found in the code or the history is reported to the owner without printing its value.

## Rules for AI agents

Agents follow everything above, and additionally:

1. **Never work on `main`.** Before the first change, create a branch named by the rules above.
2. **Commit, push, tag, release and merge only when the user asks.** Approval for one push or tag does not extend to the next.
3. **Before committing**, run `dev.py check` when the tool is available, and the project's tests. The project's `AGENTS.md` says where the `dev-workflow` clone is and how to run the tests.
4. **Add a changelog fragment** for every `feat` and `fix` branch, in the same branch.
5. **Do not edit** `CHANGELOG.md`, version numbers in project files, or anything under `.dev-workflow/` except `config.toml`.
6. **Every commit** on the branch is a clean, self-contained change in the commit format, because it lands on `main` as is. **PR title** follows the commit format too; the description says what changed, why, and how it was tested.
7. **Record significant design decisions** as an ADR and keep `README.md` and `docs/` in sync with the code.
8. **No secrets** in commits, files, logs or messages; mask values as `KEY=***`.
9. After a coherent group of changes, **propose** a release version; do not create it unasked.
10. **Before preparing a release**, compare the commits since the last tag with the fragments in `.changes/unreleased/`. If a change that users notice has no fragment (for example it was committed as `ci` or `docs`), add the fragment through its own Pull Request first, then release.
