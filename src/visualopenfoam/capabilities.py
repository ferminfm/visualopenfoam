"""Report discovery evidence without importing optional modules or starting tools."""

import platform
import shutil
from importlib.util import find_spec

from .storage import VERSION


def doctor() -> dict:
    capabilities = []

    def record(name, tool, kinds, status, evidence, version=None):
        capabilities.append({
            "schema_version": VERSION, "id": name, "status": status,
            "executable_or_module": tool, "resolved_version": version,
            "supported_input_types": kinds, "evidence": [evidence],
            "missing_requirement": tool if status == "unavailable" else None,
            "limitations": [] if status == "available" else ["No execution or reader validation."],
        })

    kinds = ["vtk", "vtu", "vtp", "pvd"]
    record("python", "python", ["openfoam_case", "manifest", "log"], "available",
           "Running interpreter", platform.python_version())
    record("exported_vtk", None, kinds, "unverified", "Metadata inventory only")
    for tool in ("vtk", "pyvista"):
        found = find_spec(tool) is not None
        record(tool, tool, ["openfoam_case", *kinds], "unverified" if found else "unavailable",
               "Module found" if found else "Module absent")
    record("pyvista_vtk", "pyvista", ["openfoam_case", *kinds], "blocked",
           "No validated field adapter")
    for name, tool, inputs in [
        ("blender", "blender", ["blender_plan"]), ("ffmpeg", "ffmpeg", ["frames"]),
        ("pvpython", "pvpython", ["openfoam_case", *kinds]),
        ("openfoam_utilities", "foamToVTK", ["openfoam_case"]),
    ]:
        found = shutil.which(tool) is not None
        status = "unverified" if found else "unavailable"
        record(name, tool, inputs, "blocked" if name == "openfoam_utilities" else status,
               "Found on PATH" if found else "Absent from PATH")
    return {"capabilities": capabilities, "policy": {"solver_execution": False, "rendering": False}}
