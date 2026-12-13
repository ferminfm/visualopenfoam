"""Extract complete linear solve records in log order, including repeated solves."""

import csv
import gzip
import io
import re
from collections.abc import Iterable, Iterator
from pathlib import Path

from .cases import NUMBER, time_key
from .storage import invalid

TIME = re.compile(r"^\s*Time\s*=\s*(\S+)\s*$")
SOLVE = re.compile(
    rf"^\s*(?P<solver>[\w][\w.-]*):\s*Solving for\s+(?P<field>[A-Za-z_][\w.-]*),\s*"
    rf"Initial residual\s*=\s*(?P<initial_residual>{NUMBER})\s*,\s*"
    rf"Final residual\s*=\s*(?P<final_residual>{NUMBER})\s*,\s*"
    r"No Iterations\s+(?P<iterations>[0-9]+)\s*$", re.ASCII
)


def extract(path: Path, field: str | None, warnings: list[dict] | None = None) -> Iterator[dict]:
    if not path.is_file():
        raise invalid("Expected a solver log file.")
    opener = gzip.open if path.suffix == ".gz" else open
    time = None
    skipped = 0
    found = False
    with opener(path, "rt", encoding="utf-8", errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            if re.match(r"^\s*Time\s*=", line):
                match = TIME.fullmatch(line)
                if not match:
                    raise invalid(f"Malformed time on line {number}.")
                time = time_key(match[1].removesuffix("s"))[1]
            elif "Solving for" in line and "Initial residual" in line:
                solve = SOLVE.fullmatch(line)
                if not solve:
                    raise invalid(f"Malformed residual on line {number}.")
                if time is None:
                    skipped += 1
                    continue
                if field is None or solve["field"] == field:
                    found = True
                    yield {"time": time, **solve.groupdict()}
    if skipped and warnings is not None:
        noun = "solve" if skipped == 1 else "solves"
        warnings.append({
            "code": "VOF-W-UNTIMED", "count": skipped,
            "message": f"Skipped {skipped} {noun} before the first 'Time =' line.",
            "remediation": "Check the log for startup solves or missing time labels.",
        })
    if not found:
        raise invalid("No matching time-stamped residual records.")


def csv_lines(rows: Iterable[dict]) -> Iterator[bytes]:
    """Yield a header and one encoded line per record."""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=["time", *SOLVE.groupindex], lineterminator="\n")
    writer.writeheader()
    yield buffer.getvalue().encode("ascii")
    for row in rows:
        buffer.seek(0)
        buffer.truncate()
        writer.writerow(row)
        yield buffer.getvalue().encode("ascii")
