"""Command-line interface and versioned result envelope."""

import argparse
import gzip
import json
import sys
import zlib
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path

from . import __version__
from .capabilities import doctor
from .cases import inventory, read_manifest
from .plans import blender_plan, declare_fields, field_plan
from .residuals import csv_lines, extract
from .review import review
from .storage import VERSION, Failure, digest, invalid, json_bytes, source_path, write_output

COMMANDS = {
    "doctor": "Report optional tools without launching them",
    "inspect-case": "List native times, fields, regions and control settings",
    "manifest": "Write a deterministic inventory with SHA-256 fingerprints",
    "residuals": "Extract time-stamped linear solver residuals from a log",
    "plan-fields": "Write a two-phase field plan",
    "plan-blender": "Write a scene and camera plan",
    "render-blender": "Write a Blender argument template (planning only)",
    "field-figures": "Write a field figure plan (planning only)",
    "gallery": "Index assets listed in a manifest",
    "review-packet": "Check listed assets against expected checksums",
    "schema": "List or display the bundled JSON schemas",
}


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def error(self, message):
        raise Failure(2, "USAGE", "Invalid command or arguments.", f"Run {self.prog} --help.")


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(prog="visualopenfoam", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--json", action="store_true", help="Emit a versioned JSON result")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in COMMANDS.items():
        command = sub.add_parser(name, help=help_text, description=help_text)
        command.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                             help="Emit a versioned JSON result")
        if name == "schema":
            command.add_argument("name", nargs="?")
        elif name == "residuals":
            command.add_argument("input", metavar="LOG")
            command.add_argument("output", metavar="CSV", nargs="?", help="New CSV file")
            command.add_argument("--field", help="Keep one exact field name")
        elif name != "doctor":
            command.add_argument("input", metavar="INPUT" if name in ("inspect-case", "manifest") else "MANIFEST")
            if name != "inspect-case":
                command.add_argument("output", help="JSON file in an existing directory")
                command.add_argument("--overwrite", action="store_true",
                                     help="Replace a previous JSON output of this command")
        if name == "manifest":
            command.add_argument("--two-phase", nargs=2, metavar=("LIQUID_FRACTION", "MIXTURE_VELOCITY"),
                                 help="Confirm two-phase model and these field meanings")
            command.add_argument("--source-units", choices=["m"])
            command.add_argument("--coordinate-system", choices=["right_handed_z_up"])
        if name in ("render-blender", "field-figures"):
            mode = command.add_mutually_exclusive_group()
            mode.add_argument("--dry-run", action="store_true", help="Write a plan only (default)")
            mode.add_argument("--execute", action="store_true", help="Unavailable in v0.1 (exit 4)")
    return parser


def schemas(name: str | None) -> dict:
    try:
        root = files("visualopenfoam.schemas")
    except ModuleNotFoundError:  # direct PYTHONPATH=src checkout
        root = Path(__file__).resolve().parents[2] / "schemas"
    bundled = {p.name.removesuffix(".schema.json"): p for p in root.iterdir()
               if p.name.endswith(".schema.json")}
    if name is None:
        return {"schemas": sorted(bundled)}
    if name not in bundled:
        raise invalid("Unknown schema. Run 'visualopenfoam schema' to list names.")
    return {"schema": json.loads(bundled[name].read_text(encoding="utf-8"))}


def manifest(args, source: Path) -> dict:
    data = inventory(source, fingerprint=True)
    if args.two_phase:
        declare_fields(data, *args.two_phase)
    if args.coordinate_system:
        data["coordinate_system"] = args.coordinate_system
    if args.source_units:
        data["source_units"] = args.source_units
    return data


def plan_or_review(args, source: Path, result: dict) -> dict:
    doc = read_manifest(source)
    checksum = digest(source)
    result["inputs"][0]["sha256"] = checksum
    if getattr(args, "execute", False):
        raise Failure(4, "MISSING-BACKEND", "No validated execution adapter in v0.1.",
                      "Omit --execute to write a plan.")
    if args.command in ("plan-fields", "field-figures"):
        result["backend"] = {"mode": "dry_run", "id": None}
        return field_plan(doc, checksum)
    if args.command in ("plan-blender", "render-blender"):
        plan = blender_plan(doc, checksum)
        result["backend"] = {"mode": "dry_run", "id": "blender",
                             "command_argv": plan["command_argv"]}
        return plan
    return review(doc, source, Path(args.output).absolute(), checksum,
                  packet=args.command == "review-packet")


def run(args, result: dict) -> dict:
    command = args.command
    if command == "doctor":
        return doctor()
    if command == "schema":
        return schemas(args.name)
    source = source_path(args.input)
    result["inputs"].append({"name": source.name})
    if command == "inspect-case":
        return inventory(source, fingerprint=False)

    if command == "residuals":
        rows = extract(source, args.field, result["warnings"])
        if args.output is None:
            records = list(rows)
            return {"count": len(records), "rows": records}
        content = csv_lines(rows)
        details = {"format": "csv"}
    else:
        details = manifest(args, source) if command == "manifest" else plan_or_review(args, source, result)
        details["generated_by"] = f"visualopenfoam {command}"
        content = [json_bytes(details)]
    record = write_output(Path(args.output), source, content, command, getattr(args, "overwrite", False))
    result["outputs"].append(record)
    result["side_effects"].append({"type": "write", "name": record["name"]})
    if command == "review-packet" and details["status"] == "partial":
        result.update(status="partial", exit_code=8)
        result["warnings"].append({
            "code": "VOF-W-PARTIAL", "message": "Incomplete artifact evidence.",
            "remediation": "List existing artifacts with expected SHA-256 digests.",
        })
    return details


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    result = {
        "schema_version": VERSION, "status": "success", "exit_code": 0,
        "command": next((a for a in argv if a in COMMANDS), ""),
        "inputs": [], "outputs": [], "backend": None, "warnings": [], "errors": [],
        "provenance": {"package_version": __version__}, "side_effects": [],
    }
    try:
        args = build_parser().parse_args(argv)
        result["details"] = run(args, result)
    except Failure as exc:
        result.update(status="error", exit_code=exc.status, errors=[exc.detail])
    except (OSError, EOFError, zlib.error) as exc:
        error = Failure(6, "FILE-ACCESS", "File access failed.",
                        "Check paths, file types and permissions.")
        if isinstance(exc, (EOFError, zlib.error, gzip.BadGzipFile)):
            error = invalid("Unreadable or incomplete compressed data.")
        result.update(status="error", exit_code=error.status, errors=[error.detail])

    if "--json" in argv:
        print(json.dumps(result, sort_keys=True))
    else:
        for item in result["errors"] + result["warnings"]:
            print(item["code"], item["message"], item["remediation"], file=sys.stderr)
        if result["outputs"]:
            print(json.dumps(result["outputs"][0], indent=2))
        elif "details" in result:
            details = result["details"]
            print(json.dumps(details.get("schema", details), indent=2, sort_keys=True))
    return result["exit_code"]
