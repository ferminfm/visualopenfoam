# File safety

Use local read-only input data and an existing output directory under your
control. Keep both stable during a run. Work in a directory where other users
cannot swap files or ancestor directories. The CLI is not a sandbox.

- Input and output paths reject traversal, globs, symlinks and special files.
  Outputs must be outside the input tree and recognizable case directories.
- Each write uses a temporary file in the destination directory. New files
  use an exclusive hard link to avoid clobbering a concurrent creation.
  JSON replacement requires explicit `--overwrite`, matching command and
  schema markers, and a single-link regular file. Markers are not authenticated.
- No dictionary code, include, solver, renderer or external utility is executed.
  The package does not install optional tools at runtime. Blender plans contain
  an argument array with automatic script execution disabled.
- Inventory and reports may contain filenames, field names, control settings
  and user-supplied manifest data. Review local outputs for sensitive content
  before sharing them. No automatic anonymization is provided.
