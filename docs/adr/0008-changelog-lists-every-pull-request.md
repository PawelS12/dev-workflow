# ADR 0008: The changelog lists every Pull Request, grouped by type, with release statistics

- **Status:** Accepted, supersedes the changelog content part of [ADR 0003](0003-changelog-from-fragments.md)
- **Date:** 2026-12-19

## Context

[ADR 0003](0003-changelog-from-fragments.md) took the changelog content only from fragments, in the Keep a Changelog sections Added, Changed and Fixed. Two releases showed the limits:

- changes without a fragment (`docs`, `ci`, `chore`) were missing completely; in v0.2.0 the shared workflows, merged as `ci`, nearly left the changelog empty of its main feature,
- the changelog did not say how much work a version contained.

Since [ADR 0005](0005-merge-commits.md) every Pull Request is exactly one merge commit on the first-parent line of `main`, titled `type: description (#number)`. That is a complete and reliable list of changes.

## Decision

- A release section lists **every merged Pull Request** since the previous tag, one entry each, grouped in sections by type in this order: Features (feat), Fixes (fix), Performance (perf), Refactoring (refactor), Documentation (docs), Tests (test), CI (ci), Chores (chore), and Other changes for titles that do not follow Conventional Commits. Release Pull Requests (`chore(release): ...`) are left out. A commit pushed to `main` directly, such as the initial commit, is an entry of its own.
- **Fragments stay, as the better description.** If a Pull Request added fragments, its entries are the fragment texts with their types; otherwise the entry is the PR title. Each Pull Request appears once. Fragments remain required on `feat` and `fix` branches and may be added for any type.
- Each entry ends with its references: the Pull Request and the short hash of its merge commit, e.g. `(#12, 1a2b3c4)`; a commit pushed to `main` directly has only its hash. On GitHub both are Markdown links to the PR and the commit (the address comes from the `origin` remote), because GitHub does not link `#12` or a hash in Markdown files by itself; elsewhere they are plain text. The merge commit identifies the whole Pull Request: `git revert -m 1 <hash>` undoes it. Breaking changes come first in their section and start with `**Breaking:**`.
- Below the heading `## [X.Y.Z] - YYYY-MM-DD` a statistics line gives the number of merged Pull Requests, the number of commits (without merge and release commits) and the time of work: the days from the first to the last commit of the version, inclusive, by author date:

  ```markdown
  ## [0.2.0] - 2026-12-15

  _4 pull requests · 8 commits · 3 days (2026-12-13 → 2026-12-15)_

  ### Features (feat)

  - `dev.py check` validates a branch before its Pull Request: ... (#6)
  ```

- The version bump is unchanged ([ADR 0003](0003-changelog-from-fragments.md)): commits and fragments, the highest bump wins.
- The format no longer follows Keep a Changelog; the heading line stays the same, so `dev.py tag`, the tag message and the GitHub Release work as before. `dev.py release` replaces the old Keep a Changelog intro of an existing `CHANGELOG.md` with the new one; older sections are not rewritten.

## Consequences

- Nothing merged is missing from the changelog, whatever its type.
- Readers see what each version contains and how long it took; the PR and commit links lead to the details.
- Changelogs are longer; `docs`, `ci` and `chore` entries are short PR titles unless a fragment describes them.
- The changelog depends on merge commits with PR titles; a squash or rebase merge would make each commit an entry.

## Addendum (2026-12-20): statistics of a major series

A major release often adds little since the last minor one, so its statistics line alone hides how much work led to it. A major release `X.0.0` (from `1.0.0` on) therefore adds a second line, counted the same way, for the whole series since the previous major release (since the first commit for `1.0.0`): `_Since the start: 16 pull requests · 33 commits · 6 days (2026-12-15 → 2026-12-20)_`. The entries still list only the changes since the previous tag. The line is left out when the series is the release itself, e.g. `2.0.0` directly after `1.0.0`.
