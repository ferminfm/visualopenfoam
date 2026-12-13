"""Read bounded OpenFOAM metadata without evaluating dictionary directives."""

import gzip
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import __version__
from .storage import VERSION, Failure, checked, digest, invalid, load_document

NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?"
NAME = re.compile(r"[a-zA-Z_][a-zA-Z0-9_.-]*")
KINDS = ("scalar", "vector", "tensor", "surface", "unknown")
EXPORTS = {".vtk": "vtk_tree", ".pvd": "pvd", ".vtu": "vtu", ".vtp": "vtp"}
CONTROL_KEYS = {
    "application", "solver", "startFrom", "startTime", "stopAt", "endTime",
    "deltaT", "writeControl", "writeInterval", "writeFormat", "writeCompression",
    "adjustTimeStep", "maxCo", "maxDeltaT", "runTimeModifiable", "timeFormat",
    "timePrecision", "purgeWrite",
}
HEADER_LIMIT = 65536


def time_key(label: str) -> tuple[Decimal, str]:
    try:
        if len(label) <= 128 and re.fullmatch(NUMBER, label):
            return Decimal(label), label
    except InvalidOperation:
        pass
    raise invalid("Invalid numeric time label.")


def read_manifest(path: Path) -> dict:
    if path.suffix.lower() == ".blend":
        raise invalid("Expected a JSON manifest. Blender scenes are unsupported.")
    doc = load_document(path)
    times, fields = doc.get("times"), doc.get("fields")
    if not (
        doc.get("schema_version") == VERSION and doc.get("canonical_read_only") is True
        and doc.get("input_kind") in ("openfoam_case", "manifest", *EXPORTS.values())
        and isinstance(doc.get("provenance"), dict)
        and isinstance(doc.get("fixture_kind", ""), str)
        and isinstance(doc.get("physical_evidence", False), bool)
        and isinstance(times, list) and all(isinstance(t, str) for t in times)
        and len(set(times)) == len(times) and isinstance(fields, list)
    ):
        raise invalid("Expected a read-only v0.1 case manifest.")
    for label in times:
        time_key(label)
    seen = set()
    for field in fields:
        if not (
            isinstance(field, dict) and field.get("kind") in KINDS
            and all(isinstance(field.get(k), str) for k in ("name", "meaning", "dimensions"))
            and NAME.fullmatch(field["name"]) and isinstance(field.get("region", ""), str)
            and NAME.fullmatch(field.get("region", "default"))
        ):
            raise invalid("Invalid field metadata.")
        key = (field.get("region", "default"), field["name"])
        if key in seen:
            raise invalid("Duplicate field in region.")
        seen.add(key)
    return doc


def _header(path: Path) -> str:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        text = stream.read(HEADER_LIMIT).decode("ascii", errors="replace")
    return re.sub(r'//[^\n]*|/\*.*?(?:\*/|\Z)|"(?:\\.|[^"\\])*"', " ", text, flags=re.S)


def _control(path: Path) -> dict:
    # Ignore nested dictionaries, include lines, expressions and multi-token values.
    text = re.sub(r"(?m)^\s*#[^\n]*", "", _header(path))
    result = {}
    depth = 0
    for part in re.split(r"([{}])", text):
        if part == "{":
            depth += 1
        elif part == "}":
            depth -= 1
        elif depth == 0:
            for statement in part.split(";")[:-1]:
                pair = statement.split()
                if len(pair) == 2 and pair[0] in CONTROL_KEYS and (
                    NAME.fullmatch(pair[1]) or re.fullmatch(NUMBER, pair[1])
                ):
                    if pair[0] in result:
                        raise invalid("Duplicate controlDict entry.")
                    result[pair[0]] = pair[1]
    return dict(sorted(result.items()))


def _field(path: Path, region: str) -> dict | None:
    name = path.stem if path.suffix == ".gz" else path.name
    if not NAME.fullmatch(name):
        return None
    text = _header(path)
    match = re.search(r"\bclass\s+(\w+Field)\s*;", text)
    if not match:
        return None
    obj = re.search(r"\bobject\s+([a-zA-Z_][a-zA-Z0-9_.-]*)\s*;", text)
    if obj and obj[1] != name:
        raise Failure(5, "FIELD-NAME", "Field object and file name disagree.",
                      "Check field names in the source metadata.")
    foam_class = match[1]
    kind = "unknown"
    if foam_class.startswith("surface"):
        kind = "surface"
    elif foam_class.startswith("vol"):
        for value in ("scalar", "vector", "tensor"):
            if foam_class.lower().endswith(value + "field"):
                kind = value
    dims = re.search(r"\bdimensions\s*\[([0-9.eE+\s-]+)\]\s*;", text)
    dimensions = "unresolved"
    if dims and len(dims[1].split()) == 7 and all(
        re.fullmatch(NUMBER, value) for value in dims[1].split()
    ):
        dimensions = "[" + " ".join(dims[1].split()) + "]"
    return {"name": name, "region": region, "kind": kind, "foam_class": foam_class,
            "dimensions": dimensions, "meaning": "unresolved"}


def _files(root: Path, regions: set[str]):
    for entry in sorted(root.iterdir()):
        if entry.name.startswith("."):
            continue
        checked(entry)
        if entry.is_file():
            yield "default", entry
        elif entry.name in regions:
            for field in sorted(entry.iterdir()):
                if checked(field).is_file():
                    yield entry.name, field


def _case(path: Path, checksums: list | None) -> dict:
    constant = checked(path / "constant")
    control = checked(path / "system/controlDict")
    if not (constant.is_dir() or control.is_file()):
        raise invalid("Expected an OpenFOAM case with constant/ or system/controlDict.")
    regions = set()
    if constant.is_dir():
        for directory in constant.iterdir():
            if checked(directory).is_dir() and NAME.fullmatch(directory.name):
                if checked(directory / "polyMesh").is_dir():
                    regions.add(directory.name)
    times = sorted((p.name for p in path.iterdir()
                    if re.fullmatch(NUMBER, p.name) and checked(p).is_dir()), key=time_key)
    data = {}
    records = {}
    if control.is_file():
        data = _control(control)
        if checksums is not None:
            checksums.append({"relative_path": "system/controlDict", "sha256": digest(control)})
    for time in times:
        for region, file in _files(path / time, regions):
            info = _field(file, region)
            if not info:
                continue
            key = region, info["name"]
            if key not in records:
                records[key] = {**info, "times": []}
            record = records[key]
            if any(record[k] != v for k, v in info.items()) or record["times"][-1:] == [time]:
                raise Failure(5, "FIELD-DRIFT", "Duplicate or inconsistent field headers.",
                              "Check classes, dimensions and compressed copies across times.")
            record["times"].append(time)
            if checksums is not None:
                checksums.append({"relative_path": file.relative_to(path).as_posix(),
                                  "sha256": digest(file)})
    if not regions or any(key[0] == "default" for key in records):
        regions.add("default")
    return {"input_kind": "openfoam_case", "times": times, "control_dict": data,
            "regions": sorted(regions), "fields": [records[k] for k in sorted(records)],
            "reader_backends": ["pvpython", "pyvista_vtk"],
            "limitations": ["Header inventory only. Field meanings require explicit confirmation.",
                            "Only literal control entries are listed. Includes are not evaluated."]}


def inventory(path: Path, *, fingerprint: bool) -> dict:
    if path.is_file() and path.suffix == ".json":
        return read_manifest(path)
    checksums = [] if fingerprint else None
    if path.is_dir() and (checked(path / "system").exists() or checked(path / "constant").exists()):
        result = _case(path, checksums)
    else:
        candidates = sorted(path.iterdir()) if path.is_dir() else [path]
        files = [f for f in candidates if f.suffix.lower() in EXPORTS and checked(f).is_file()]
        if not files:
            raise invalid("Expected an OpenFOAM case, manifest or VTK-family export.")
        result = {"input_kind": "vtk_tree" if path.is_dir() else EXPORTS[path.suffix.lower()],
                  "times": [], "fields": [], "regions": [], "artifact_count": len(files),
                  "reader_backends": ["exported_vtk", "pvpython", "pyvista_vtk"],
                  "limitations": ["File extensions only. Arrays, times and geometry are unverified."]}
        if fingerprint:
            checksums = [{"relative_path": f.name, "sha256": digest(f)} for f in files]
    return {"schema_version": VERSION, "canonical_read_only": True, **result,
            "provenance": {"package_version": __version__, "input_checksums": checksums,
                           "available_native_time_count": len(result["times"])}}
