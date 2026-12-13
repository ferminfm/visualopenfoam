"""Index explicitly listed artifacts relative to the manifest directory."""

import re
from pathlib import Path

from .storage import VERSION, checked, digest, invalid, unsafe


def review(doc: dict, source: Path, output: Path, checksum: str, *, packet: bool) -> dict:
    entries = doc.get("artifacts", [])
    if not isinstance(entries, list):
        raise invalid("Expected an array of artifact records.")
    records = []
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise invalid("Each artifact needs a relative path.")
        relative = Path(entry["path"])
        if relative.is_absolute() or not relative.name:
            raise unsafe()
        path = checked(source.parent / relative)
        if path in (source, output) or path in seen:
            raise unsafe()
        seen.add(path)
        expected = entry.get("sha256")
        if expected is not None and not (
            isinstance(expected, str) and re.fullmatch("[0-9a-f]{64}", expected)
        ):
            raise invalid("Expected a lowercase SHA-256 digest.")
        record = {"path": relative.as_posix(), "status": "missing"}
        if path.exists():
            if not path.is_file() or path.stat().st_nlink != 1:
                raise unsafe()
            actual = digest(path)
            if expected and expected != actual:
                raise invalid("Artifact checksum mismatch.")
            record.update(status="verified" if expected else "present",
                          sha256=actual, bytes=path.stat().st_size)
        records.append(record)
    records.sort(key=lambda item: item["path"])
    result = {"schema_version": VERSION, "manifest_sha256": checksum, "artifacts": records,
              "path_base": "source_manifest_directory"}
    if packet:
        complete = records and all(item["status"] == "verified" for item in records)
        result.update(
            status="complete" if complete else "partial",
            source_manifests=[source.name], native_times=doc["times"],
            fields=[{key: f[key] for key in ("name", "kind", "dimensions", "meaning")}
                    for f in doc["fields"]],
            scientific_warnings=["File integrity only. Generation history and physical validity are unverified."],
            checksums=[{"path": source.name, "sha256": checksum}] + [
                {"path": item["path"], "sha256": item["sha256"]}
                for item in records if "sha256" in item
            ],
            inspection_instructions=["Compare the listed hashes with independent records.",
                                     "Check native times, units, field labels and generation commands."],
        )
    return result
