# ADR 0002: CLI contract and exit codes

Status: accepted.

Use one `visualopenfoam` command, named subcommands, versioned JSON results,
stable exit-code meanings, and non-interactive execution. Planning and execution
are distinct. Stable machine-readable behavior is required for automation and CI;
human diagnostics remain available on stderr.
