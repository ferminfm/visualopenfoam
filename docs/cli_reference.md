# CLI reference for v0.1

All commands are non-interactive. Use `--help` for argument details.
Each `OUTPUT` is a JSON file, except the optional CSV for `residuals`.
Use an existing parent directory outside the case. By default an existing
output causes exit 7. With `--overwrite`, JSON replacement requires matching
version and command markers. CSV files always require a new name.

| Command | Result |
|---|---|
| `doctor` | Python version and presence of optional modules and executables. Discovery never launches tools or verifies their operation. |
| `inspect-case INPUT` | Inventory a case, exported file, flat export directory or case manifest. |
| `manifest INPUT OUTPUT` | Write the inventory, including SHA-256 for recognized case files or exports. For a JSON input, reuse its recorded inventory. |
| `residuals LOG [CSV] [--field NAME]` | Return matching residual rows or write CSV. |
| `plan-fields MANIFEST OUTPUT` | Plan liquid fraction, derived complement, interface reconstruction and mixture speed. |
| `field-figures MANIFEST OUTPUT` | Write the field plan for review. |
| `plan-blender MANIFEST OUTPUT` | Write a three-take storyboard with coordinate and time mapping. |
| `render-blender MANIFEST OUTPUT` | Write the storyboard with a Blender argument template. |
| `gallery MANIFEST OUTPUT` | Write a JSON index over explicitly listed files. |
| `review-packet MANIFEST OUTPUT` | Write an integrity report including source checksum, scientific caveats and artifact status. |
| `schema [NAME]` | List schema names or print one schema, for example `schema case_manifest`. |

## Input limits

- Case identification uses `system/controlDict` or `constant/`. Numeric time
  directories, including exponent notation, are listed at the case root.
  Named regions use `constant/REGION/polyMesh`. Processor trees are ignored.
- Up to 64 KiB per header or control file is scanned. Fields need simple names
  and a recognizable `class ...Field;` entry. Seven numeric dimension exponents
  are recognized. Gzip field files are supported. This is a metadata scan.
  It cannot verify field contents, mesh validity or case completeness.
- `control_dict` reports selected literal top-level entries such as `application`,
  `startTime`, `deltaT`, `endTime` and `writeInterval` as strings. Nested settings,
  substitutions, includes, expressions and custom syntax can be omitted.
- Export classification uses `.vtk`, `.vtu`, `.vtp` and `.pvd` extensions only.
  Reader candidates are informational. No referenced files are followed.
- Logs may be plain text or gzip with a `.gz` suffix. The parser accepts numeric
  `Time = ...` lines followed by standard `SOLVER: Solving for FIELD, Initial residual
  = ..., Final residual = ..., No Iterations N` records. It preserves numeric text
  and repeated solves. An optional trailing `s` is removed from the time, so
  `Time = 0.001s` produces `0.001`.
- The parser skips well-formed solves before the first `Time =` line, including
  startup `pcorr` solves. It reports the skipped count in a `VOF-W-UNTIMED`
  warning in the JSON envelope or on stderr. Malformed time or solve records
  and logs with no matching time-stamped solves return 3. Unsupported lines
  may be skipped. CSV export streams rows to a temporary file. JSON output
  retains matching rows in memory.

## Planning and review

Use `manifest --two-phase LIQUID_FRACTION MIXTURE_VELOCITY` only for a verified
two-phase model. Both fields must be present at every listed time, in the
same region and with compatible dimensions. For Blender plans also pass
`--source-units m --coordinate-system right_handed_z_up` when applicable.
See the [synthetic example](../examples/synthetic/minimal_case_manifest.json).
`field-figures` and `render-blender` default to `--dry-run`. Explicit `--execute`
returns 4 without writing or invoking any tool.

The [review workflow](pipeline.md) describes the optional `artifacts` array.
Input manifests must be valid UTF-8 JSON objects of at most 16 MiB.

## Results and exit codes

With `--json`, stdout contains one [result envelope](../schemas/command_result.schema.json).
The `details` member contains the inventory, plan, rows or report on success.
Without the flag, read commands print formatted JSON, writes print a file
receipt, and diagnostics go to stderr. Help and version always print text.

| Code | Meaning |
|---:|---|
| 0 | Success |
| 2 | CLI usage error |
| 3 | Invalid or unsupported input, checksum mismatch or no matching residuals |
| 4 | Required execution backend unavailable |
| 5 | Unresolved scientific semantics or inconsistent field metadata |
| 6 | Unsafe path or file access failure |
| 7 | Overwrite refused |
| 8 | Partial review packet written |
| 9 | Reserved for external command failure |
| 10 | Reserved for external command timeout |
| 78 | Reserved for unimplemented commands |
