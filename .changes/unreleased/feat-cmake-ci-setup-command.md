---
type: feat
---
`cmake-ci.yml` has a `setup-command` input, like `build-test.yml`: a bash command run before CMake configures the project, e.g. to install libraries the project depends on (`sudo apt-get update && sudo apt-get install --yes libboost-dev`). Without it, a CMake project with dependencies missing on the GitHub runners could not use the shared workflow.
