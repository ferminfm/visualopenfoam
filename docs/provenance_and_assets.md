# Provenance and assets

Keep cases, logs, field exports, figures, videos, Blender scenes and computed
results outside the repository. Use tiny [synthetic fixtures](synthetic_fixture_policy.md)
for reproducible tests.

A generated case manifest records the package version, time labels, field
headers and SHA-256 hashes for recognized fields and the control dictionary.
It does not fingerprint the complete mesh, all dictionaries or the solver.
Field and Blender plans reference the input manifest hash. Command receipts
include output size and SHA-256.

When producing figures separately, preserve the generation command, software
versions, sampling and color choices, time mapping, coordinate transform and
limitations alongside each asset. The [review packet](pipeline.md) checks
listed file hashes only. Retain independent provenance for all supplied files.
