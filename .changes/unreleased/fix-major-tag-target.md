---
type: fix
---
`dev.py tag` prints a command that points the major tag (`v1`) at the release commit (`"vX.Y.Z^{}"`); before, it pointed at the release tag object, which made a tag of a tag.
