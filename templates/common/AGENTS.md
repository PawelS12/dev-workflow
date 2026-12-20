# AGENTS.md

Instructions for AI agents working on {{project}}.

## Workflow

Follow @.dev-workflow/workflow.md (branches, commits, changelog fragments, releases, rules for agents). That file is managed by [dev-workflow](https://github.com/PawelS12/dev-workflow): do not edit it, `dev.py sync` refreshes it.

- dev-workflow tools: `python {{dev_py}} <command>`, e.g. `check`, `release --dry-run`.
- Before committing, run `python {{dev_py}} check` and the tests.

## Build and test

```bash
{{build_command}}
{{test_command}}
```

## This project

<!-- What the project is, how the code is organized and the conventions agents must follow. -->
