# Related tools

- OpenFOAM provides solvers, case structure, native fields, and its own
  post-processing ecosystem. OpenFOAM documents VTK-backed run-time
  post-processing and ParaView integration:
  <https://doc.openfoam.com/2212/tools/post-processing/function-objects/graphics/runtime-postprocessing/>.
- ParaView/VTK provide mature scientific readers, filters, and rendering.
- PyVista wraps `vtkOpenFOAMReader` and exposes time and patch selection:
  <https://docs.pyvista.org/api/readers/_autosummary/pyvista.openfoamreader>.
- Blender supports background command-line rendering without a display. Its
  argument order and script auto-execution behavior are security-relevant:
  <https://docs.blender.org/manual/en/latest/advanced/command_line/render.html>
  and <https://docs.blender.org/manual/en/latest/advanced/scripting/security.html>.
