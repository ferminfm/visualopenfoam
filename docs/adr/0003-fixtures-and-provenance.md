# ADR 0003: Synthetic fixtures and external real data

Status: accepted.

Track only tiny original synthetic fixtures. Keep real CFD inputs and generated
media external, then record checksums, redacted identifiers, versions, plans,
commands, limitations, and inspection instructions. This avoids repository
bloat, privacy/licensing ambiguity, and the misuse of one case as universal test
evidence.
