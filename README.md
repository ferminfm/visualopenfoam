# VisualOpenFOAM

Inspect OpenFOAM case metadata and export linear solver residuals on Linux with
Python 3.10 or newer. The CLI reads files directly. It has no runtime dependencies
outside the standard library and never launches a solver or edits a case.

Version 0.1.0 also writes two-phase field plans, Blender storyboards, artifact
indexes and checksum reports. **Rendering and field computation are unavailable.**
VTK-family support covers file inventory only. Tests use synthetic inputs.
Real-case compatibility and physical accuracy remain unverified.

## Install from a checkout

Run these commands at the repository root in a Bash shell.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
visualopenfoam --version
```

Expected output is `visualopenfoam 0.1.0`. Pip needs setuptools 77 or newer
at build time. The same commands are available through `python -m visualopenfoam`.

## Inspect a case

This example creates a temporary **non-physical** case with two field headers
at each time and a short log. Use the same shell for the remaining examples.
For your own data, substitute your case directory and log file. Keep output
files outside the case. The CLI rejects paths containing symlinks or glob
characters (`*?[]`) by design (exit 6).

```bash
work=$(mktemp -d)
python examples/synthetic/make_example.py "$work/case"
visualopenfoam inspect-case "$work/case" --json | python -c '
import json, sys
case = json.load(sys.stdin)["details"]
print(case["times"])
print([field["name"] for field in case["fields"]])
print(case["control_dict"]["deltaT"])'
```

```text
['0', '0.001']
['U', 'alpha.phase']
0.001
```

Times retain their directory spelling and are sorted numerically. The inventory
includes readable field classes, dimensions, regions and literal control entries.
It skips dictionary expansion and field values. See the [parser limits](docs/cli_reference.md).

## Export plot data

```bash
visualopenfoam residuals "$work/case/log.example" "$work/Ux.csv" --field Ux >/dev/null
cat "$work/Ux.csv"
```

```csv
time,solver,field,initial_residual,final_residual,iterations
0,smoothSolver,Ux,0.2,1e-05,3
0.001,smoothSolver,Ux,0.1,2e-06,2
```

Omit the CSV path for JSON rows. Repeated solves stay in log order.
These are reported linear solver residuals. They cannot establish physical
accuracy or overall convergence.

## Write a manifest and plan

A plain `manifest INPUT OUTPUT` leaves field meanings unresolved. For this
synthetic example, explicitly declare the liquid fraction and mixture velocity.
Only make these declarations for your own case after checking the model,
dimensions and field meanings.

```bash
visualopenfoam manifest "$work/case" "$work/case.json" --two-phase alpha.phase U >/dev/null
visualopenfoam plan-fields "$work/case.json" "$work/fields.json" --json | python -c '
import json, sys
plan = json.load(sys.stdin)["details"]
print([item["calculation"] for item in plan["products"]])'
```

```text
['alpha.phase', '1-alpha.phase', 'iso(alpha.phase, 0.5)', 'mag(U)']
```

Each write targets one new file in an existing directory. Add `--json` for a
versioned result envelope, including on errors. See the [command reference](docs/cli_reference.md)
for overwrite rules, exit codes, `doctor`, `schema`, asset review and Blender planning.

## Development

```bash
python scripts/validate_contracts.py
python -m unittest discover -s tests
```

Read the [architecture](docs/architecture.md), [scientific conventions](docs/scientific_semantics.md)
and [file safety rules](docs/security.md). Only tiny synthetic examples belong in Git.

[MIT](LICENSE) © 2026 Fermín Franco Medrano
