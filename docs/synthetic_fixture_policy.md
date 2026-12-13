# Synthetic Fixture Policy

Repository fixtures are tiny, hand-authored, redistributable, and explicitly
non-physical. They exist to test parsing, schemas, safety, deterministic plans,
and labels.

Allowed fixtures include metadata manifests, a few numeric samples with known
closed-form results, tiny original VTK-family files when their provenance and
license are explicit, malformed structures, and programmatically created
temporary symlink/path cases.

Forbidden tracked fixtures include real/raw OpenFOAM time directories,
`processor*` trees, meshes from private or unclear sources, production VTK/PVD
exports, `.blend` files, render frames, videos, unpublished data,
and copied examples with uncertain licensing.

Before adding a fixture, record origin, author/generator, license, byte size,
expected behavior, scientific/non-physical status, and regeneration command if
generated. If any item is uncertain, keep it local and record the blocker.

Keep any future real-case checks local. Share only reviewed, redacted evidence
with checksums and a description of the test conditions.
