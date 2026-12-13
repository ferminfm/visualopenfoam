# From inventory to review

1. Use `inspect-case` to check time labels, regions and available field headers.
   Read the solver log separately with `residuals`. A log time need not have
   a corresponding saved field directory.
2. Run `manifest` outside the case to record file fingerprints. Declare field
   meanings only if you can verify the [scientific assumptions](scientific_semantics.md).
3. Use `plan-fields` or `plan-blender` to produce a reviewable plan. Inspect
   thresholds, units, coordinate conventions and native states before using an
   external visualization tool. The Blender argument array contains a placeholder
   for a reviewed scene. The CLI never loads a scene.
4. To index results from another tool, put a copy of the case manifest next to
   the assets and add an `artifacts` array. Each path must be relative to that
   manifest directory. For example, a fragment for a locally exported CSV is
   `"artifacts": [{"path": "Ux.csv"}]`. Supply an optional lowercase `sha256`
   per entry from an independent record.
5. Use `gallery` for a sorted JSON index and `review-packet` for an integrity
   report. An empty list, absent files or missing expected hashes produce a
   partial packet and exit 8. A checksum mismatch returns 3 without writing.
   Complete means every listed file matched its expected hash. Generation
   history, sampling choices and scientific accuracy require separate review.
