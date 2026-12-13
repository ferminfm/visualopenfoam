# ADR 0004: Explicit safe execution

Status: accepted.

Planning never launches a backend. Future rendering and field commands must
use dry runs by default. Execution requires explicit opt-in, a safe output
root, a reviewed plan checksum, bounded overwrite, argument arrays, timeouts
and redacted logs. Solver execution and canonical case mutation are excluded.
