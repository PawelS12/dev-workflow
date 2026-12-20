# ADR 0010: GitHub settings through the GitHub CLI, on top of the project's own rules

- **Status:** Accepted
- **Date:** 2026-12-20

## Context

The workflow depends on GitHub settings: merge commits only, titled after the Pull Request ([ADR 0005](0005-merge-commits.md)), deletion of merged branches, and a ruleset for `main` that requires a Pull Request, blocks force pushes and deletion and, once CI exists, requires its checks. Setting them by hand in every repository is slow and easy to get slightly wrong. The names of the required checks are only known after CI has run once, and some jobs run only on Pull Requests (`pr-lint`) or only on tags (`release`).

`dev.py` uses the standard library only and keeps no credentials. The GitHub CLI `gh` is already used for Pull Requests and holds the login.

## Decision

- `dev.py github` calls the GitHub REST API through `gh api`. It sets the merge settings and creates or updates the ruleset `protect-<branch>` for the default branch (`~DEFAULT_BRANCH`). `dev.py init --github` runs the same step after copying the templates; in `init` a failure is a warning, because the GitHub repository may not exist yet.
- The command **adds to what the project has**: other rules, bypass actors and pull request parameters such as required approvals are kept; only the merge method is set to merge commits. Existing required checks stay unless `--require-checks` is given.
- `dev.py github --require-checks` takes the checks that ran on the newest Pull Request (or `--pr N`), skipping jobs that were skipped, and requires them with "up to date with the branch". It refuses while CI is still running, so the list is complete.
- It refuses when the default branch is not the configured one (`master`): renaming stays a decision of the user, printed by `init`.
- `--dry-run` reads the current state and prints what would change. A run that finds everything in place changes nothing.

## Consequences

- A repository is configured with two commands, before and after its first Pull Request, and can be checked again at any time.
- Running the command again is safe; it never removes a rule the project added.
- `gh` must be installed and logged in; without it the command fails with instructions, and `init` still works.
- The required checks follow the job names: after renaming or adding jobs, run `--require-checks` again.
