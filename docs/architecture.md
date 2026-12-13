# Architecture

VisualOpenFOAM separates metadata collection, visualization planning and
artifact review. The core uses only the Python standard library.

| Module in `src/visualopenfoam` | Responsibility |
|---|---|
| `cli` | Parse arguments, load schemas, emit result envelopes and stable exit codes |
| `capabilities` | Discover optional tools without executing them |
| `cases` | Scan case headers and validate manifest structure |
| `residuals` | Extract time-stamped linear solves and serialize CSV |
| `plans` | Check explicit scientific declarations and generate field or scene plans |
| `review` | Index and fingerprint user-listed artifacts |
| `storage` | Check paths, normalize JSON, hash files and publish single-file outputs |

The [command contract](../contracts/cli_command_contract.json) defines the
non-interactive interface. The [schemas](../schemas/) are packaged directly
from the repository. Version 0.1.0 retains the original result envelope and
adds a residual extraction command. [Design decisions](adr/) document the
execution boundary. The backend and scene contracts describe requirements for
future adapters as well as today's planning constraints.

See the [workflow](pipeline.md), [file safety rules](security.md),
[asset policy](provenance_and_assets.md) and [related tools](landscape.md).
