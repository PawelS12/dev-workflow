# AGENTS.md

Instructions for AI agents working on this repository.

## What this repository is

`dev-workflow`: shared release tooling, conventions and reusable GitHub Actions workflows for other projects. Projects do not include it as a submodule: they call its workflows with `uses: PawelS12/dev-workflow/.github/workflows/<name>.yml@v1` and run `tools/dev.py` from a local clone ([ADR 0001](docs/adr/0001-no-submodules.md)).

The plan is in [docs/roadmap.md](docs/roadmap.md). Each stage there is one branch, so the checked-out branch shows the stage in progress; paths the roadmap lists for later stages may not exist yet.

## Workflow

Follow @docs/workflow.md (branches, commits, changelog fragments, releases, rules for agents). In this repository the file is the source; in projects it is the managed copy `.dev-workflow/workflow.md`.

## Rules specific to this repository

- `tools/dev.py` uses the **Python standard library only** (Python 3.11+, for `tomllib`) and must run on Windows and Linux.
- Every `dev.py` command needs tests in `tests/`; run them with `python -m unittest discover -s tests`.
- Before committing, run `python tools/dev.py check`; install the hook once per clone with `python tools/dev.py install-hook`.
- Shared workflows in `.github/workflows/` (all except `self-*.yml`), the behaviour of `dev.py`, the templates in `templates/` and the Claude Code plugin in `claude-plugin/` are what projects use: changes to them are `feat` or `fix` with a changelog fragment, never `ci` or `chore`. Only `self-ci.yml` and `self-release.yml`, the CI of this repository, are `ci`.
- Shared workflows are public API. Renaming or removing an input, or changing behaviour incompatibly, is a breaking change and needs a new major tag (`v2`).
- `docs/workflow.md` is distributed to every project: keep it concise, universal and free of project-specific details.
- Documentation, code and commit messages are in English.
- A new design decision gets an ADR in `docs/adr/`.
