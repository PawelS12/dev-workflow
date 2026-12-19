# ADR 0003: Changelog content comes from fragments, versions from commits

- **Status:** Accepted; the changelog content part is superseded by [ADR 0008](0008-changelog-lists-every-pull-request.md), the version bump rules still apply
- **Date:** 2026-12-15

## Context

Every commit on `main` follows Conventional Commits (since [ADR 0005](0005-merge-commits.md), all commits of a branch land on `main` together with a merge commit titled after the PR), and user-visible changes also add a changelog fragment. Generating the changelog from both would list most changes twice. Commit titles are short, technical and limited to 72 characters; fragments are written for readers of the changelog.

## Decision

- The content of a changelog section comes **only from fragments** in `.changes/unreleased/`, grouped by type: `feat` → Added, `fix` → Fixed, `refactor`/`perf` → Changed. Fragments with `breaking: true` are listed first and marked.
- **Commits and fragments** since the previous tag decide the version bump, computed by `dev.py` itself: a breaking change (`!`, a `BREAKING CHANGE:` footer or `breaking: true` in a fragment) bumps MAJOR (MINOR while in `0.x`), `feat` bumps MINOR, `fix`, `perf` and `refactor` bump PATCH; the highest bump wins. Commits that do not follow Conventional Commits are ignored. Commits do not appear in the changelog.
- `dev.py check` and CI require a fragment on `feat` and `fix` branches, so no user-visible change is lost.
- If the commits require a bump but there are no fragments (for example only `refactor` without fragments), the release still happens with a section stating "Internal changes only."

## Consequences

- No need to match fragments to commits; the release tool stays simple.
- The changelog is as good as the fragments; missing fragments are caught by CI, not at release time.
- No external changelog generator is needed. git-cliff was considered, but with the content coming from fragments it would only compute the version, which does not justify installing it on every machine and in CI.
