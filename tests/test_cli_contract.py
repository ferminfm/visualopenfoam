"""End-to-end CLI checks on synthetic, non-physical inputs only."""

import csv
import gzip
import hashlib
import io
import json
import os
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples.synthetic.make_example import LOG, create
from visualopenfoam import __version__
from visualopenfoam.cli import COMMANDS, main

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "examples/synthetic/minimal_case_manifest.json"
CONTRACT = json.loads((ROOT / "contracts/cli_command_contract.json").read_text())


def validate_schema(name, value):
    """Use the optional test dependency for full schema validation in CI."""
    schema = json.loads((ROOT / f"schemas/{name}.schema.json").read_text())
    if Draft202012Validator is not None:
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(value)
    else:
        missing = set(schema["required"]) - value.keys()
        if missing:
            raise AssertionError(f"Missing required {name} properties: {missing}")


class CliTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.case = self.root / "case"
        self.out = self.root / "output.json"
        self.doc = self.root / "manifest.json"
        self.doc.write_bytes(FIXTURE.read_bytes())

    def invoke(self, *args, code=0):
        output = io.StringIO()
        errors = io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            status = main([*map(str, args), "--json"])
        self.assertEqual(status, code, output.getvalue())
        result = json.loads(output.getvalue())
        self.assertEqual(errors.getvalue(), "")
        validate_schema("command_result", result)
        self.assertEqual(result["exit_code"], code)
        self.assertEqual(result["provenance"]["package_version"], __version__)
        self.assertTrue(set(CONTRACT["json_envelope_required"]) <= result.keys())
        if code not in (0, 8):
            self.assertEqual(result["status"], "error")
            self.assertTrue(result["errors"][0]["code"].startswith("VOF-E-"))
            self.assertTrue(result["errors"][0]["remediation"])
            self.assertEqual(result["side_effects"], [])
        else:
            documents = {
                "manifest": "case_manifest", "inspect-case": "case_manifest",
                "plan-fields": "field_plan", "field-figures": "field_plan",
                "plan-blender": "blender_plan", "render-blender": "blender_plan",
                "review-packet": "review_packet",
            }
            if result["command"] in documents:
                validate_schema(documents[result["command"]], result["details"])
        return result

    def change_doc(self, **changes):
        doc = json.loads(self.doc.read_text())
        doc.update(changes)
        self.doc.write_text(json.dumps(doc))


class ContractTests(CliTest):
    def test_all_help_and_version(self):
        self.assertEqual(set(COMMANDS), {item["name"] for item in CONTRACT["commands"]})
        for argv in (["--version"], ["--help"], *([name, "--help"] for name in COMMANDS)):
            with redirect_stdout(io.StringIO()) as output, self.assertRaises(SystemExit) as exc:
                main(argv)
            self.assertEqual(exc.exception.code, 0)
            self.assertIn("visualopenfoam", output.getvalue())

    def test_usage_errors(self):
        for args in [[], ["bad"], ["manifest"], ["field-figures", "in", "out", "--exec"],
                     ["render-blender", "in", "out", "--execute", "--dry-run"]]:
            self.invoke(*args, code=2)

    def test_doctor_never_executes(self):
        with patch.object(subprocess, "Popen", side_effect=AssertionError), patch.dict(os.environ, PATH=""):
            data = self.invoke("doctor")
        self.assertEqual(data["side_effects"], [])
        capabilities = {c["id"]: c for c in data["details"]["capabilities"]}
        self.assertEqual(capabilities["python"]["status"], "available")
        self.assertEqual(capabilities["blender"]["status"], "unavailable")
        self.assertEqual(capabilities["openfoam_utilities"]["status"], "blocked")
        contract = json.loads((ROOT / "contracts/backend_capability_contract.json").read_text())
        for capability in capabilities.values():
            validate_schema("backend_capability", capability)
            self.assertTrue(set(contract["doctor_fields"]) <= capability.keys())

    def test_schema_lookup(self):
        names = self.invoke("schema")["details"]["schemas"]
        self.assertEqual(len(names), 6)
        for name in names:
            schema = self.invoke("schema", name)["details"]["schema"]
            self.assertEqual(schema, json.loads((ROOT / f"schemas/{name}.schema.json").read_text()))
        self.invoke("schema", "../LICENSE", code=3)

    def test_bad_manifests(self):
        for content in ("[]", "{}", '{"a":1,"a":2}', "{", '{"x":NaN}'):
            self.doc.write_text(content)
            self.invoke("plan-fields", self.doc, self.out, code=3)
        self.assertFalse(self.out.exists())


class CaseTests(CliTest):
    def setUp(self):
        super().setUp()
        create(self.case)

    def test_numeric_order_and_literal_controls(self):
        for label in ["2", "10", ".2", "-1e-3", "0.orig", "processor0", "1.00000000000000001", "1"]:
            (self.case / label).mkdir()
        (self.case / "system/controlDict").write_text(
            "/* deltaT 1; */ FoamFile { application ignore; } // endTime 0;\n"
            '#include "unused"\napplication demo; deltaT 1e-5; functions { endTime 1; }\n'
            "endTime $end; startTime 0;"
        )
        result = self.invoke("inspect-case", self.case)["details"]
        self.assertEqual(result["times"], ["-1e-3", "0", "0.001", ".2", "1", "1.00000000000000001", "2", "10"])
        self.assertEqual(result["control_dict"], {"application": "demo", "deltaT": "1e-5", "startTime": "0"})
        self.assertEqual([f["meaning"] for f in result["fields"]], ["unresolved"] * 2)

    def test_region_and_gzip(self):
        (self.case / "constant/fluid/polyMesh").mkdir(parents=True)
        (self.case / "0/fluid").mkdir()
        with gzip.open(self.case / "0/fluid/U.gz", "wb") as stream:
            stream.write((self.case / "0/U").read_bytes())
        result = self.invoke("inspect-case", self.case)["details"]
        self.assertEqual(result["regions"], ["default", "fluid"])
        self.assertEqual(result["fields"][-1]["times"], ["0"])
        self.assertEqual(result["fields"][-1]["kind"], "vector")
        self.invoke("manifest", self.case, self.out, "--two-phase", "alpha.phase", "U", code=5)

    def test_drift_or_missing_snapshot(self):
        path = self.case / "0/U"
        path.write_text(path.read_text().replace("0 1 -1", "0 0 0"))
        self.invoke("inspect-case", self.case, code=5)
        path.unlink()
        self.invoke("manifest", self.case, self.out, "--two-phase", "alpha.phase", "U", code=5)
        self.assertFalse(self.out.exists())

    def test_manifest_is_read_only_and_deterministic(self):
        def snapshot():
            return {p: p.read_bytes() for p in self.case.rglob("*") if p.is_file()}
        before = snapshot()
        result = self.invoke("manifest", self.case, self.out)
        self.invoke("manifest", self.case, self.doc.parent / "second.json")
        self.assertEqual(self.out.read_bytes(), (self.root / "second.json").read_bytes())
        self.assertEqual(before, snapshot())
        self.assertNotIn(str(self.root), self.out.read_text())
        self.assertEqual(result["outputs"][0]["sha256"], hashlib.sha256(self.out.read_bytes()).hexdigest())
        checksums = result["details"]["provenance"]["input_checksums"]
        self.assertEqual(len(checksums), 5)
        for item in checksums:
            self.assertEqual(item["sha256"], hashlib.sha256(before[self.case / item["relative_path"]]).hexdigest())
        self.invoke("plan-fields", self.out, self.root / "plan", code=5)

    def test_explicit_semantics_to_plans(self):
        self.invoke("manifest", self.case, self.out, "--two-phase", "alpha.phase", "U",
                    "--source-units", "m", "--coordinate-system", "right_handed_z_up")
        for command in ("plan-fields", "plan-blender"):
            self.invoke(command, self.out, self.root / command)

    def test_exports_and_unknown_inputs(self):
        path = self.root / "example.vtp"
        path.write_text("synthetic placeholder")
        data = self.invoke("manifest", path, self.out)["details"]
        self.assertEqual(data["input_kind"], "vtp")
        self.assertEqual(data["times"], [])
        self.assertTrue(data["limitations"])
        self.invoke("inspect-case", self.root / "missing", code=3)
        self.invoke("inspect-case", self.case / "constant", code=3)


class ResidualTests(CliTest):
    def test_pcorr_preamble(self):
        log = self.root / "log"
        pcorr = ("GAMG: Solving for pcorr, Initial residual = 1, "
                 "Final residual = 1e-06, No Iterations 4\n")
        log.write_text(pcorr * 2 + LOG)
        result = self.invoke("residuals", log)
        rows = result["details"]["rows"]
        self.assertEqual([(r["time"], r["field"]) for r in rows], [("0", "Ux"), ("0.001", "Ux")])
        self.assertEqual([w["count"] for w in result["warnings"]], [2])

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(main(["residuals", str(log), str(self.out), "--field", "Ux"]), 0)
        self.assertIn("Skipped 2", errors.getvalue())
        self.assertEqual(list(csv.DictReader(self.out.read_text().splitlines())), rows)

        log.write_text(pcorr.replace("1e-06", "nan") + LOG)
        self.invoke("residuals", log, code=3)

    def test_time_with_seconds_suffix(self):
        log = self.root / "log"
        log.write_text(LOG.replace("0.001", "0.001s"))
        result = self.invoke("residuals", log)
        self.assertEqual([r["time"] for r in result["details"]["rows"]], ["0", "0.001"])
        self.assertEqual(result["warnings"], [])

    def test_repeated_solves_and_csv(self):
        log = self.root / "test.gz"
        with gzip.open(log, "wt") as stream:
            stream.write(LOG + LOG.splitlines()[-1] + "\n" + LOG.replace("Ux", "p"))
        data = self.invoke("residuals", log)["details"]
        self.assertEqual(data["count"], 5)
        self.assertEqual([r["time"] for r in data["rows"]], ["0", "0.001", "0.001", "0", "0.001"])
        self.invoke("residuals", log, self.out, "--field", "Ux")
        self.assertEqual(list(csv.DictReader(self.out.read_text().splitlines())), data["rows"][:3])
        self.invoke("residuals", log, self.out, code=7)

    def test_malformed_logs_never_publish_partial_csv(self):
        log = self.root / "log"
        for text in ("", "No solves", LOG.splitlines()[1], LOG + "Time = bad\n", LOG.replace("0.1,", "nan,")):
            log.write_text(text)
            self.invoke("residuals", log, self.out, code=3)
            self.assertFalse(self.out.exists())
        log.write_text(LOG)
        self.invoke("residuals", log, "--field", "unknown", code=3)


class PlanningTests(CliTest):
    def test_dry_runs(self):
        for command in ("plan-fields", "plan-blender", "render-blender", "field-figures"):
            target = self.root / command
            before = set(self.root.iterdir())
            with patch.object(subprocess, "Popen", side_effect=AssertionError):
                result = self.invoke(command, self.doc, target)
            self.assertEqual(set(self.root.iterdir()) - before, {target})
            self.assertEqual(result["details"], json.loads(target.read_text()))
            plan = result["details"]
            self.assertIs(plan["dry_run"], True)
            if "blender" in command:
                self.assertFalse(plan["native_time_mapping"]["interpolate_cfd_states"])
                self.assertEqual(len(plan["takes"]), 3)
                self.assertIn("--disable-autoexec", plan["command_argv"])
            else:
                products = {item["id"]: item for item in plan["products"]}
                self.assertEqual(products["derived_gas_complement"]["calculation"], "1-alpha.phase")
                self.assertEqual(products["mixture_speed"]["public_label"], "mixture-velocity magnitude")
                self.assertEqual(plan["scientific_semantics"]["thresholds"]["interface_band"],
                                 "0.1 < alpha.phase < 0.9")

    def test_execution_unavailable(self):
        for name in ("render-blender", "field-figures"):
            with patch.object(subprocess, "Popen", side_effect=AssertionError):
                self.invoke(name, self.doc, self.out, "--execute", code=4)
            self.assertFalse(self.out.exists())

    def test_semantic_gates(self):
        original = self.doc.read_bytes()
        for changes in [{"phase_model": "unknown"}, {"times": []},
                        {"provenance": {"available_native_time_count": 20}},
                        {"fields": []}]:
            self.doc.write_bytes(original)
            self.change_doc(**changes)
            self.invoke("plan-fields", self.doc, self.out, code=5)
        self.doc.write_bytes(original)
        self.change_doc(source_units="unknown")
        self.invoke("plan-blender", self.doc, self.out, code=5)
        self.change_doc(fields=[{**f, "dimensions": "unresolved"} for f in json.loads(original)["fields"]])
        self.invoke("plan-fields", self.doc, self.out, code=5)

    def test_asset_integrity(self):
        asset = self.root / "sample.txt"
        asset.write_text("synthetic")
        sha = hashlib.sha256(asset.read_bytes()).hexdigest()
        self.change_doc(artifacts=[{"path": asset.name, "sha256": sha}])
        self.invoke("gallery", self.doc, self.out)
        self.assertEqual(json.loads(self.out.read_text())["artifacts"][0]["sha256"], sha)
        result = self.invoke("review-packet", self.doc, self.root / "review.json")
        self.assertEqual(result["details"]["status"], "complete")
        asset.write_text("changed")
        self.invoke("review-packet", self.doc, self.root / "bad.json", code=3)

    def test_missing_assets(self):
        self.change_doc(artifacts=[{"path": "absent.png"}])
        result = self.invoke("review-packet", self.doc, self.out, code=8)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(json.loads(self.out.read_text())["artifacts"][0]["status"], "missing")


class BoundaryTests(CliTest):
    def test_overwrite(self):
        self.invoke("plan-fields", self.doc, self.out)
        self.invoke("plan-fields", self.doc, self.out, code=7)
        self.invoke("plan-blender", self.doc, self.out, "--overwrite", code=7)
        self.invoke("plan-fields", self.doc, self.out, "--overwrite")
        self.out.write_text("unrelated file")
        self.invoke("plan-fields", self.doc, self.out, "--overwrite", code=7)
        self.assertEqual(self.out.read_text(), "unrelated file")

    def test_concurrent_creation(self):
        real_link = os.link

        def race(src, dst, **kwargs):
            self.out.write_text("concurrent writer")
            real_link(src, dst, **kwargs)

        with patch("os.link", race):
            self.invoke("plan-fields", self.doc, self.out, code=7)
        self.assertEqual(self.out.read_text(), "concurrent writer")
        self.assertFalse(list(self.root.glob(".vof-*")))

    def test_no_case_writes(self):
        create(self.case)
        target = self.case / "0/result"
        self.invoke("manifest", self.case, target, code=6)
        self.invoke("residuals", self.case / "log.example", target, code=6)
        self.invoke("plan-fields", self.doc, target, code=6)
        self.assertFalse(target.exists())

    def test_unsafe_paths(self):
        self.out.symlink_to(self.doc)
        self.invoke("inspect-case", self.out, code=6)
        self.invoke("plan-blender", self.doc, self.out, "--overwrite", code=6)
        self.invoke("plan-fields", self.doc, self.doc, "--overwrite", code=6)
        link = self.root / "linked"
        link.symlink_to(self.root)
        self.invoke("plan-fields", self.doc, link / "out", code=6)
        self.invoke("plan-fields", self.doc, self.root / "../escape", code=6)
        self.invoke("plan-fields", self.doc, self.root / "*.json", code=6)
        os.mkfifo(self.root / "pipe")
        self.invoke("inspect-case", self.root / "pipe", code=6)
        create(self.case)
        (self.case / "0/linked").symlink_to(self.doc)
        self.invoke("inspect-case", self.case, code=6)

    def test_unsafe_assets(self):
        for path in ["../outside", str(self.doc), "manifest.json", "output.json"]:
            self.change_doc(artifacts=[{"path": path}])
            self.invoke("gallery", self.doc, self.out, code=6)

    def test_hardlinks_and_unsupported_scene(self):
        os.link(self.doc, self.out)
        self.invoke("plan-blender", self.doc, self.out, "--overwrite", code=6)
        scene = self.root / "scene.blend"
        scene.write_bytes(self.doc.read_bytes())
        self.invoke("render-blender", scene, self.out, code=3)

    def test_duplicate_time_value_fails_planning(self):
        self.change_doc(times=["0", "0.0"])
        self.invoke("plan-fields", self.doc, self.out, code=5)

    def test_inconsistent_header(self):
        create(self.case)
        path = self.case / "0/U"
        path.write_text(path.read_text().replace("object U", "object V"))
        self.invoke("inspect-case", self.case, code=5)
