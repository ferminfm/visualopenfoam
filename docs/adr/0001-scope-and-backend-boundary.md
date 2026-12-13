# ADR 0001: Scope and backend boundary

Status: accepted.

VisualOpenFOAM is an orchestration, semantics, and provenance layer. OpenFOAM,
ParaView/VTK/PyVista, Blender, and ffmpeg remain external engines. This keeps the
core package small, testable without heavy tools, and honest about numerical and
rendering ownership. It also means availability is capability-driven and real
integration support requires separate evidence.
