# ADR 0006: Release through a Pull Request, tag after the merge

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The first plan was: `dev.py release` commits `chore(release): vX.Y.Z` and creates the tag locally on `main`, then the user runs `git push --follow-tags`. The `main` ruleset requires a Pull Request for every change and has no bypass, so that push is rejected. Adding a bypass would let releases skip review and CI.

## Decision

A release has two steps, both run on an up-to-date `main`:

1. `dev.py release` computes the version, creates the branch `chore/release-vX.Y.Z` and commits there: version files, the new `CHANGELOG.md` section and the removal of the consumed fragments. The branch is pushed and merged through a normal Pull Request titled `chore(release): vX.Y.Z`.
2. After the merge, `dev.py tag` creates the annotated tag `vX.Y.Z` on the merge commit. The version comes from the newest section of `CHANGELOG.md`, and the tag message holds that section. Pushing the tag starts the release workflow, which builds, tests and publishes the GitHub Release.

`dev.py` never pushes, opens Pull Requests or merges; it prints the commands to run.

## Consequences

- Nothing bypasses the protection of `main`; a release gets the same CI as any other change.
- A release takes two commands and one merge instead of one command.
- The tag always points to a commit that is on `main`.
- Changes merged between steps 1 and 2 would be tagged without being in the changelog; `dev.py tag` refuses when `main` has commits after the release merge.
