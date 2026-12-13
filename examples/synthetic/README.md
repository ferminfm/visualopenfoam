# Synthetic fixtures

Fermín Franco Medrano, MIT. Both examples are original, non-physical metadata
for parser and planning tests. They contain no mesh, solution or measurement.

- `minimal_case_manifest.json` (751 bytes) declares two fields, two time labels,
  and coordinate conventions for both plan types.
- Run `python examples/synthetic/make_example.py "$work/case"` from the repository
  root with `work` set to a temporary directory. The generator writes 732 bytes
  across six files in a new directory. Expect two time labels, two field names
  and two residual records. The directory cannot be used for a simulation.
