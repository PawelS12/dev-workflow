---
name: adopt
description: Set a new or existing project up with dev-workflow - run dev.py init, fill in AGENTS.md from the code, merge existing files with the templates, rename master, place the baseline tag, configure GitHub and open the adoption Pull Request. Use when the user wants to adopt, set up or start using dev-workflow in a repository.
argument-hint: "[preset]"
---

# Adopt dev-workflow in a project

Set the project in the current repository up with dev-workflow. `dev.py init` copies the templates; you add what needs judgement: instructions written from the code, files merged instead of replaced, the steps in the right order. Follow `docs/workflow.md` of dev-workflow (it becomes the project's `.dev-workflow/workflow.md`).

An argument names the language preset, e.g. `cpp` (`dev.py init --list` shows them); without one, `init` detects it. Argument: $ARGUMENTS

## Ground rules

- **Ask before each step that leaves the machine or rewrites history**: pushes, Pull Requests, tags, renaming branches, GitHub settings. One approval covers one step.
- **Never merge** the adoption Pull Request yourself, and never delete the project's content: existing files are merged, not replaced.
- Commit only what the user agreed to, in the commit format, without `--no-verify`.

## 1. dev-workflow clone

dev-workflow runs from a clone next to the project. If `../dev-workflow/tools/dev.py` does not exist, propose `git clone https://github.com/PawelS12/dev-workflow.git ../dev-workflow`. If it exists, bring it up to date (`git -C ../dev-workflow pull --ff-only`). Below, `<dev.py>` is that path.

## 2. Look at the project

- Not a git repository yet: propose `git init -b main`.
- Uncommitted changes: stop and ask the user to commit or stash them.
- Note the branch (`main` or `master`), the remote (`git remote -v`; is it on GitHub?), existing tags, the build system, how tests run, where the version is, and which of `AGENTS.md`, `CLAUDE.md`, `README.md`, `.gitignore`, `.clang-format` already exist.

## 3. Preview

Run `python <dev.py> init --dry-run` (with the preset, if given) and explain the result: preset, files to create and to keep (with their differences), warnings, notes, the baseline tag. If the detected preset is wrong, run it again with the right one. If no preset matches and `generic` is used, tell the user that a preset for the language in dev-workflow is the better long-term choice. Agree the plan with the user before changing anything.

## 4. Before the adoption branch

These steps change `main` or GitHub, so each one needs approval:

1. **`master`**: if `init` warned about it, run the rename commands it printed, one by one (local rename, push `main`, `gh repo edit --default-branch main`, delete `master` on the remote).
2. **Version**: the version files must hold one `X.Y.Z` version (e.g. `project(App VERSION 1.0)` must become `1.0.0`). Agree the current version with the user; the fix itself goes into the adoption branch.
3. **Baseline tag**: if the project has history and no release tag, put an annotated tag of the agreed version on the current `main` (`git tag -a vX.Y.Z -m "vX.Y.Z: baseline before dev-workflow" main`, then push it). The first release then counts only the changes after adoption.

## 5. Adoption branch

1. `git switch -c chore/adopt-dev-workflow`, then `python <dev.py> init [preset]`.
2. Make the files fit the project:
   - **`AGENTS.md`**: fill in "This project" from the code: what it is, how it is organized, conventions, and the real build and test commands (run them to check, when it is cheap). If the project already had an `AGENTS.md`, keep it and add what dev-workflow needs: "Follow @.dev-workflow/workflow.md", the `dev.py` command, and running `check` and the tests before committing.
   - **`CLAUDE.md`**: it must contain `@AGENTS.md`. If it held instructions, propose moving them to `AGENTS.md`.
   - **`README.md`**: keep it; add the version badge below the title (`[![version](https://img.shields.io/badge/version-X.Y.Z-blue)](CHANGELOG.md)`, the version agreed above), because `release` updates it.
   - **`.gitignore`**: add the template lines that apply to the project; keep the project's own lines.
   - **Version files**: write the version as `X.Y.Z` where `.dev-workflow/config.toml` expects it.
   - **`generic` preset**: fill in the commands in `.github/workflows/ci.yml` and `AGENTS.md`, and the version files in `.dev-workflow/config.toml`.
   - **Dependencies** (`cpp`): if the project needs libraries that the GitHub runners lack (e.g. Boost), install them with `setup-command` in `ci.yml`, and limit `os` to the systems where that works.
   - **`.clang-format`** (`cpp`): CI now checks formatting. Ask whether to format the sources in a separate commit (`chore: format the sources with clang-format`), to adjust the style, or to turn the check off (`clang-format: false` in `ci.yml`).
   - **`docs/architecture.md`**: propose a short Mermaid diagram of the components, based on the code.
3. Build and test locally when possible, then run `python <dev.py> check`. Commit as `chore: adopt dev-workflow`; keep separate concerns (formatting, version fix) in their own commits.

## 6. GitHub and the Pull Request

1. With approval: `python <dev.py> github --dry-run`, show it, then `python <dev.py> github` (merge commits only, deletion of merged branches, ruleset `protect-main`). It needs a GitHub repository; if there is none, propose creating it (`gh repo create`) first.
2. With approval: push the branch and open the Pull Request `chore: adopt dev-workflow`. The description says what was added, what was merged by hand, the baseline tag and how it was tested; end it with the line naming your tool.
3. Wait for CI (`gh pr checks <number> --watch`); fix failures on the branch.
4. When CI has finished, with approval: `python <dev.py> github --require-checks --dry-run`, then without `--dry-run`. Then ask the user to merge.

## 7. Afterwards

`git switch main`, `git pull --ff-only`, delete the local branch. Summarize what is set up and what is next: work on `<type>/<description>` branches with fragments for `feat` and `fix`, and release with `/dev-workflow:release`.
