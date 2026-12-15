# ADR 0005: Merge Pull Requests with a merge commit instead of squash-merging

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The workflow started with squash merges: one commit on `main` per Pull Request, titled after the PR. The first merge showed the cost: the individual commits of the branch disappear from `main` and remain only in the Pull Request on GitHub, so `git log` and `git blame` lose the real history of the change.

GitHub offers three merge methods:

- **squash**: one commit per PR; branch commits are discarded,
- **rebase**: all branch commits replayed on top of `main`; linear history, but nothing marks where a PR starts and ends,
- **merge commit**: all branch commits kept, plus a merge commit that joins them to `main`; the PR boundary is visible in the history.

## Decision

- Pull Requests are merged with **a merge commit** only. Squash and rebase are disabled in the repository settings and in the `main` ruleset; *Require linear history* is off.
- The merge commit is titled after the PR (repository setting *Default commit message: Pull request title and description*), so it follows Conventional Commits too, e.g. `feat: load house layout from JSON (#12)`.
- Every commit of a branch must follow Conventional Commits, because each one lands on `main`. The `commit-msg` hook, `dev.py check` and the PR lint workflow validate all commits of the branch and the PR title.
- Branches are cleaned up before review: fix-up commits are folded into the commits they correct.
- Branches are updated by rebasing on `main`, so a branch does not contain merges of `main` into itself.

## Consequences

- `main` keeps the full history of every branch, and each PR is visible as one merge commit; `git log --first-parent main` lists one line per PR.
- A whole PR can be reverted with one `git revert -m 1 <merge commit>`.
- More discipline on branches: no "wip" or "fix typo" commits may reach `main`.
- The version bump (ADR 0003) counts the branch commits and the merge commit; a change may be counted twice, which does not matter, since only the highest bump (major, minor, patch) is used. The changelog comes from fragments, so nothing is listed twice.
