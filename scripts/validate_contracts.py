"""Parse and minimally cross-check architecture JSON without optional packages."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = {
    "doctor",
    "inspect-case",
    "manifest",
    "residuals",
    "plan-fields",
    "plan-blender",
    "render-blender",
    "field-figures",
    "gallery",
    "review-packet",
    "schema",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    json_paths = sorted((ROOT / "contracts").glob("*.json"))
    json_paths += sorted((ROOT / "schemas").glob("*.json"))
    json_paths += sorted((ROOT / "examples" / "synthetic").glob("*.json"))
    assert json_paths, "no architecture JSON found"
    loaded = {path.relative_to(ROOT).as_posix(): load(path) for path in json_paths}
    cli = loaded["contracts/cli_command_contract.json"]
    assert {item["name"] for item in cli["commands"]} == COMMANDS
    assert cli["exit_codes"]["not_implemented"] == 78
    assert loaded["contracts/scientific_semantics_contract.json"]["velocity"]["meaning"] == "mixture_velocity"
    assert loaded["contracts/scene_camera_contract.json"]["time_mapping"]["interpolate_cfd_states"] is False
    for key, document in loaded.items():
        if key.startswith("schemas/"):
            assert document.get("$schema"), f"schema declaration missing: {key}"
    print(f"VALID: parsed {len(loaded)} JSON files and matched {len(COMMANDS)} CLI contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
