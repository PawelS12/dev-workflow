---
type: feat
---
`dev.py check` validates a branch before its Pull Request: the branch name, every commit message since `main` (format, length, no merge or fix-up commits) and the changelog fragment required on `feat` and `fix` branches. `dev.py install-hook` adds a `commit-msg` hook that rejects badly formatted commit messages as they are written.
