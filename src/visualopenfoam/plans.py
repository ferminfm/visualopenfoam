"""Construct metadata-only plans. No backend is invoked."""

from .cases import time_key
from .storage import VERSION, Failure


def unresolved(message: str) -> Failure:
    return Failure(5, "SEMANTICS", message,
                   "Confirm field meanings, dimensions, time coverage and coordinates in the manifest.")


def declare_fields(doc: dict, fraction: str, velocity: str) -> None:
    if fraction == velocity:
        raise unresolved("Two distinct fields are required.")
    for name, meaning in [(fraction, "liquid_volume_fraction"), (velocity, "mixture_velocity")]:
        matches = [f for f in doc["fields"] if f["name"] == name]
        if len(matches) != 1 or matches[0]["meaning"] != "unresolved":
            raise unresolved("Expected one unassigned field per declared name.")
        matches[0]["meaning"] = meaning
    doc["phase_model"] = "two_phase"
    _confirmed_fields(doc)


def _confirmed_fields(doc: dict) -> tuple[str, str]:
    times = doc["times"]
    values = [time_key(label)[0] for label in times]
    if values != sorted(set(values)):
        raise unresolved("Plans require distinct, increasing native times.")
    count = doc["provenance"].get("available_native_time_count", len(times))
    if (not times or type(count) is not int or count < len(times)
            or len(times) < min(count, 8)):
        raise unresolved("Insufficient native time coverage.")
    if doc.get("phase_model") != "two_phase":
        raise unresolved("A two-phase complement requires a confirmed two-phase model.")

    def select(meaning, kind, units):
        matches = [f for f in doc["fields"] if f["meaning"] == meaning]
        if len(matches) != 1:
            raise unresolved(f"Expected one explicit {meaning} field.")
        field = matches[0]
        expected_class = "vol" + kind.title() + "Field"
        if (field["kind"] != kind or field["dimensions"] not in units
                or field.get("foam_class", expected_class) != expected_class
                or field.get("times", times) != times):
            raise unresolved(f"Check type, dimensions and native times for {meaning}.")
        return field

    fraction = select("liquid_volume_fraction", "scalar", ("dimensionless", "[0 0 0 0 0 0 0]"))
    velocity = select("mixture_velocity", "vector", ("length/time", "[0 1 -1 0 0 0 0]"))
    if fraction.get("region", "default") != velocity.get("region", "default"):
        raise unresolved("Fields must share a region.")
    return fraction["name"], velocity["name"]


def field_plan(doc: dict, checksum: str) -> dict:
    alpha, velocity = _confirmed_fields(doc)
    masks = {"liquid_rich": f"{alpha} >= 0.9", "gas_rich": f"{alpha} <= 0.1",
             "interface_band": f"0.1 < {alpha} < 0.9"}

    def product(key, field, calculation, label, units, limitation, iso=None):
        return {"id": key, "source_fields": [field], "calculation": calculation,
                "public_label": label, "limitations": [limitation],
                "units_or_units_gate": units, "native_times": doc["times"],
                "mask_plane_seed_or_iso_value": iso,
                "sampling_and_color_parameters": {"sampling": "native", "color_range": "pending"},
                "input_and_output_checksums": {"manifest_sha256": checksum, "output": None}}

    return {
        "schema_version": VERSION, "dry_run": True, "output_root": ".",
        "native_times": doc["times"],
        "scientific_semantics": {"thresholds": masks, "physical_boundaries": False,
                                 "interpolate_cfd_states": False, "blocked": ["pressure", "derivatives"]},
        "products": [
            product("liquid_fraction", alpha, alpha, "liquid volume fraction", "1",
                    "Thresholds are reproducibility parameters."),
            product("derived_gas_complement", alpha, f"1-{alpha}", "derived gas volume fraction",
                    "1", "Derived two-phase complement. This product uses no independent gas field."),
            product("interface", alpha, f"iso({alpha}, 0.5)", f"{alpha}=0.5 interface reconstruction",
                    "1", "Smoothing adds no numerical resolution.", 0.5),
            product("mixture_speed", velocity, f"mag({velocity})", "mixture-velocity magnitude",
                    "verify length and time units before plotting", "No phase-specific velocity."),
        ],
    }


def blender_plan(doc: dict, checksum: str) -> dict:
    alpha, _ = _confirmed_fields(doc)
    if doc.get("coordinate_system") != "right_handed_z_up" or doc.get("source_units") != "m":
        raise unresolved("Only right-handed Z-up coordinates in metres are supported.")
    return {
        "schema_version": VERSION, "dry_run": True, "output_root": ".",
        "manifest_sha256": checksum,
        "coordinate_transform": {"source": "right_handed_z_up", "units": "m",
                                 "source_to_world": "identity", "world_to_blender": "identity",
                                 "axis_mapping": ["X", "Y", "Z"], "handedness": "right"},
        "scene": {"geometry": f"{alpha}=0.5 interface reconstruction",
                  "materials": ["liquid_interface", "section_plane", "background"],
                  "fps": 24, "acceptance_checks": ["no_clipping", "target_retained",
                      "outlet_not_visibly_truncated", "legend_readable", "native_time_disclosed"]},
        "takes": [
            {"type": "axial_or_side_context", "motion": "lateral track", "view": "side"},
            {"type": "oblique_structure", "motion": "dolly in", "distance_fraction": 0.25},
            {"type": "section_or_field_context", "motion": "vertical track", "view": "section"},
        ],
        "native_time_mapping": {"times": doc["times"], "mapping": "hold",
                                "interpolate_cfd_states": False,
                                "disclosure": "Camera motion adds no CFD states."},
        "command_argv": ["blender", "--background", "--factory-startup", "--disable-autoexec",
                         "<reviewed-scene.blend>", "--render-output", "//frames/frame_####", "--render-anim"],
        "limitations": ["Template only. Geometry, camera framing and a reviewed scene are required."],
    }
