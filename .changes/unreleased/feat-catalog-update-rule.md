---
type: feat
---
The workflow asks to keep the owner's catalog of repositories current: it is updated through its own Pull Request after a release and after a repository is created, renamed, or changes its description or visibility, and agents propose it. The `/dev-workflow:release` skill does it step by step when `../project-catalog/tools/catalog.py` exists: a `docs/update-<project>-vX.Y.Z` branch, `catalog.py update` and a Pull Request, with the user's approval.
