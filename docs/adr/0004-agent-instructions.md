# ADR 0004: Agent instructions through AGENTS.md and a shared workflow file

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

Work in the projects is partly done by AI coding agents: Claude Code locally and in the cloud, and possibly others (Codex, Cursor, GitHub Copilot). They must follow the same workflow as people. Personal agent settings on one machine are not visible to cloud agents or to other contributors, so the rules must live in each repository. Copying them by hand would let projects drift apart.

Claude Code reads `CLAUDE.md` and supports `@path` imports. Most other agents read `AGENTS.md` and do not follow imports.

## Decision

- Every project has:
  - `AGENTS.md`: the main instructions: what the project is, how to build and test, project-specific rules, and a reference to the shared workflow:

    ```markdown
    ## Workflow
    Follow @.dev-workflow/workflow.md (branches, commits, changelog fragments, releases, rules for agents).
    ```

  - `CLAUDE.md`: a single line `@AGENTS.md`, so Claude Code reads the same content.
- The shared rules are one file, [docs/workflow.md](../workflow.md), written for people and agents. `dev.py init` installs it as `.dev-workflow/workflow.md`; `dev.py sync` refreshes it to the version of the local `dev-workflow` clone.
- The managed copy starts with a comment naming the `dev-workflow` version it came from. `dev.py check` warns when it differs from the source.
- `AGENTS.md` and `CLAUDE.md` are created by `init` from templates and then owned by the project; `sync` never overwrites them.

## Consequences

- One source of rules for every project and every agent; an update is a `dev-workflow` release followed by `dev.py sync`.
- The rules are readable without any tool: plain Markdown inside the repository.
- `dev-workflow` itself follows the same structure: its `AGENTS.md` refers to `docs/workflow.md` directly.
