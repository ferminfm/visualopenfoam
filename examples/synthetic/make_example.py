"""Create a tiny non-physical example in a new directory. MIT, Fermín Franco Medrano."""

import argparse
from pathlib import Path

LOG = """Time = 0
smoothSolver: Solving for Ux, Initial residual = 0.2, Final residual = 1e-05, No Iterations 3
Time = 0.001
smoothSolver: Solving for Ux, Initial residual = 0.1, Final residual = 2e-06, No Iterations 2
"""


def create(root: Path) -> None:
    root.mkdir()
    (root / "constant").mkdir()
    (root / "system").mkdir()
    (root / "system/controlDict").write_text(
        "// Synthetic metadata only\napplication exampleSolver;\n"
        "startTime 0;\nendTime 0.001;\ndeltaT 0.001;\n", encoding="ascii"
    )
    (root / "log.example").write_text(LOG, encoding="ascii")
    for label in ("0", "0.001"):
        directory = root / label
        directory.mkdir()
        for name, kind, units in [
            ("U", "volVectorField", "0 1 -1 0 0 0 0"),
            ("alpha.phase", "volScalarField", "0 0 0 0 0 0 0"),
        ]:
            (directory / name).write_text(
                f"// Non-physical header only\nFoamFile {{ class {kind}; object {name}; }}\n"
                f"dimensions [{units}];\n", encoding="ascii"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    create(parser.parse_args().directory)
