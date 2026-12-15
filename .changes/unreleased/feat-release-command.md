---
type: feat
---
`dev.py release` prepares a release branch: it computes the next version from commits and changelog fragments, updates the version files listed in `.dev-workflow/config.toml`, writes the new `CHANGELOG.md` section and removes the consumed fragments. After the release Pull Request is merged, `dev.py tag` creates the annotated tag with the changelog section as its message. No dependencies beyond Python 3.11.
