---
type: feat
---
`dev.py github` applies the GitHub settings of the workflow through the GitHub CLI: merge commits only, titled after the Pull Request, deletion of merged branches and the ruleset `protect-main` (Pull Request required, no force push, no deletion), keeping rules the project already has. After CI has run on a Pull Request, `dev.py github --require-checks` makes its checks required. `dev.py init --github` applies the settings while setting a project up, and `--dry-run` shows the changes first.
