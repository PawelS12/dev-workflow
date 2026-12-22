---
name: release
description: Release a project that uses dev-workflow - preview the next version and changelog with dev.py, add missing changelog fragments, open the release Pull Request, tag the merge and check the GitHub Release. Use when the user asks to release, cut, publish or tag a new version of the project.
argument-hint: "[X.Y.Z]"
---

# Release with dev-workflow

Release the project in the current repository by following its `.dev-workflow/workflow.md` (Changelog and versions, Rules for AI agents). `dev.py` does every mechanical step; your job is to check its output, explain it, and ask before every step that leaves the machine.

An argument such as `1.0.0` means "release this exact version" (`dev.py release --version 1.0.0`); without one, `dev.py` computes the version. Argument: $ARGUMENTS

In the dev-workflow repository itself, `<dev.py>` is `tools/dev.py` and the rules are `docs/workflow.md`; skip steps 1.1–1.3 (`sync` does not run there).

## Ground rules

- **Ask before each push, tag push, Pull Request and GitHub change**, one at a time. Approval of one step does not cover the next.
- **Never merge** the release Pull Request yourself: the user merges it.
- Never edit `CHANGELOG.md` or version numbers by hand, and never use `--no-verify` or force pushes.
- Show the commands' relevant output, not just your summary.

## 1. Find dev.py and check the setup

1. The project's `AGENTS.md` says how to run dev-workflow, e.g. `python ../dev-workflow/tools/dev.py <command>`. Use that path; if it is missing, try `../dev-workflow/tools/dev.py`. If neither exists, stop and tell the user to clone dev-workflow next to the project or to set it up with `/dev-workflow:adopt`.
2. Make sure the dev-workflow clone is current: `git -C <clone> fetch --tags` and compare it with its `origin/main`. If it is behind, propose `git -C <clone> pull --ff-only`.
3. Run `python <dev.py> sync --check`. If the shared rules in `.dev-workflow/workflow.md` are out of date, propose updating them first through their own Pull Request (`docs: sync the dev-workflow rules`), then continue.
4. The release starts from an up-to-date `main` with a clean working tree. If the tree has changes, stop and ask. Otherwise switch to `main` and run `git pull --ff-only`.

## 2. Preview

Run `python <dev.py> release --dry-run` (add `--version X.Y.Z` if given) and show the result: previous and next version, the reason for the bump, and the changelog section.

- "nothing to release" means there is no `feat`, `fix`, `perf`, `refactor` or breaking change since the last tag. Explain it and stop.
- Read every entry as a user of the project would. If a change that users notice is described only by a short Pull Request title (for example it was merged as `ci`, `docs` or `chore`), propose adding a fragment for it **through its own Pull Request** first: a branch such as `docs/changelog-<topic>`, a file `.changes/unreleased/<name>.md` whose `type` is chosen by who notices the change, CI, and the user merges it. Then run the dry run again.
- If a "real release would stop here" message appears, fix the cause first (wrong branch, unclean tree, `main` not in sync with `origin`).
- Ask the user to confirm the version and the section before going on.

## 3. Release Pull Request

1. Run `python <dev.py> release` (with the same `--version`, if any). It creates the branch `chore/release-vX.Y.Z` with one commit; show `git show --stat HEAD`.
2. With the user's approval, push the branch (`git push -u origin chore/release-vX.Y.Z`) and open the Pull Request titled `chore(release): vX.Y.Z`. The description lists the version files, the changelog section in short, the reason for the bump, and how it was checked; end it with the line naming your tool, as `workflow.md` asks.
3. Wait for CI (`gh pr checks <number> --watch`) and report the result. If a check fails, show the log (`gh run view <id> --log-failed`) and fix the cause on the release branch.
4. Ask the user to merge the Pull Request, and wait until they say it is merged.

## 4. Tag and publish

1. `git switch main`, `git pull --ff-only`, delete the local release branch (`git branch -D chore/release-vX.Y.Z`: it was merged with a merge commit).
2. Run `python <dev.py> tag`. It creates the annotated tag on the merge commit and prints the push commands.
3. With the user's approval, push the tag (`git push origin vX.Y.Z`). If `dev.py tag` also printed commands that move a major tag (`v1`), ask separately before running them.
4. The tag starts the project's release workflow. Find its run (`gh run list --branch vX.Y.Z --limit 1`), watch it (`gh run watch <id> --exit-status`) and check the page: `gh release view vX.Y.Z`. Report the URL.

## 5. Afterwards

- If a project catalog clone exists next to the project (`../project-catalog/tools/catalog.py`) and the released project is not the catalog itself, offer to update it. With the user's approval, in that clone: `git switch main`, `git pull --ff-only`, `git switch -c docs/update-<project>-vX.Y.Z`, `python tools/catalog.py update`; show `git diff --stat` and any warnings, commit `docs: update <project> to vX.Y.Z`, push and open the Pull Request. The user merges it.
- Summarize: version, tag, Release URL, and what is left (for example a moved major tag).
