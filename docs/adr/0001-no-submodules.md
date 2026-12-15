# ADR 0001: Share tooling through reusable workflows, not git submodules

- **Status:** Accepted
- **Date:** 2026-11-30

## Context

Several projects need the same release tooling, changelog configuration and CI. The tooling must live in one place and be versioned, so a fix reaches every project without copy-pasting.

The obvious option is a git submodule in each project. Submodules, however:

- require `git clone --recursive` or an extra `git submodule update --init`; a plain clone produces an empty directory,
- pin an exact commit, so every update means a commit in every consuming project,
- check out a detached HEAD, which is easy to commit on by mistake,
- add friction for anyone else who clones the project.

## Decision

- CI is shared through **reusable GitHub Actions workflows** (`on: workflow_call`) in this repository. A project references them with `uses: PawelS12/dev-workflow/.github/workflows/<name>.yml@v1`.
- This repository is versioned with SemVer tags plus a moving major tag (`v1`). Projects pin the major tag and receive compatible fixes automatically.
- Local tooling (`tools/dev.py`) runs from a single local clone of this repository; projects do not vendor it.
- Project-specific files (`.clang-format`, `.gitignore`, PR template, workflow callers) are copied once by `dev.py init`, then owned by the project.
- A project may override the shared `cliff.toml` by providing its own.

## Consequences

- Projects stay plain repositories: `git clone` is enough.
- Updating CI for all projects is a release of this repository.
- This repository must stay **public**, so its workflows can be called from any repository.
- Local releases require a local clone of `dev-workflow` and `git-cliff` (`pip install git-cliff`).
- A breaking change in a shared workflow requires a new major tag (`v2`), and projects migrate deliberately.

## Scope

This decision is only about how `dev-workflow` itself reaches projects. Projects may use git submodules for their own dependencies:

- the shared workflows take a `submodules` input (default `recursive`) passed to `actions/checkout`,
- `dev.py release` treats a modified or uninitialized submodule as an unclean working tree,
- `dev.py init` sets the input in the copied workflow callers when the project has a `.gitmodules` file.
