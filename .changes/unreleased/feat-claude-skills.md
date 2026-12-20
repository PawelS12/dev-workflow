---
type: feat
---
A Claude Code plugin with two skills that run dev-workflow step by step and ask before every push, tag, Pull Request and GitHub change. `/dev-workflow:release` previews the version, reviews the changelog for changes described only by a PR title, opens the release Pull Request, tags it after your merge and checks the GitHub Release. `/dev-workflow:adopt` sets a project up: `dev.py init`, `AGENTS.md` written from the code, existing files merged with the templates, `master` renamed, the baseline tag, the GitHub settings and the adoption Pull Request. Install it with `/plugin marketplace add PawelS12/dev-workflow` and `/plugin install dev-workflow@dev-workflow`; its version follows dev-workflow.
