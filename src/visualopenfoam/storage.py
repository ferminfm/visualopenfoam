"""Local file policy for read-only inputs and single-file outputs."""

import hashlib
import json
import os
import secrets
import stat
from collections.abc import Iterable
from pathlib import Path

VERSION = "0.1.0"


class Failure(Exception):
    def __init__(self, status: int, code: str, message: str, remedy: str):
        self.status = status
        self.detail = {"code": "VOF-E-" + code, "message": message, "remediation": remedy}
        super().__init__(message)


def invalid(message: str) -> Failure:
    return Failure(3, "VALIDATION", message, "Check the input format and command help.")


def unsafe() -> Failure:
    return Failure(6, "UNSAFE-PATH", "Unsafe or ambiguous file path.",
                   "Use regular files outside case trees for output. Avoid links, globs and '..'.")


def checked(path: Path) -> Path:
    """Reject links at any level, including dangling ones."""
    if ".." in path.parts or any(char in str(path) for char in "*?[]\0"):
        raise unsafe()
    path = path.absolute()
    for part in (*reversed(path.parents), path):
        try:
            mode = part.lstat().st_mode
        except FileNotFoundError:
            break
        if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise unsafe()
    return path


def source_path(value: str) -> Path:
    if not value:
        raise unsafe()
    path = checked(Path(value))
    if not path.exists():
        raise invalid("Input does not exist.")
    return path


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def json_bytes(data: dict) -> bytes:
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def _unique_keys(items: list) -> dict:
    result = {}
    for key, value in items:
        if key in result:
            raise invalid("Duplicate JSON key.")
        result[key] = value
    return result


def load_document(path: Path) -> dict:
    if not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
        raise invalid("Expected a JSON file of at most 16 MiB.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
        if isinstance(data, dict):
            json_bytes(data)  # reject non-finite numbers
            return data
    except (ValueError, RecursionError):
        pass
    raise invalid("Expected a valid JSON object.")


def _refused() -> Failure:
    return Failure(7, "OVERWRITE-REFUSED", "Output already exists.",
                   "Choose a new file or use --overwrite for a prior JSON output of this command.")


def write_output(target: Path, source: Path, content: Iterable[bytes], command: str,
                 overwrite: bool) -> dict:
    """Publish a completed file atomically in an existing, user-selected directory."""
    target = checked(target)
    if target == source or source in target.parents or not target.parent.is_dir():
        raise unsafe()
    for parent in target.parents:
        if (parent / "system/controlDict").exists() or (parent / "constant").is_dir():
            raise unsafe()
    previous = None
    if target.exists():
        previous = target.stat()
        if not target.is_file() or previous.st_nlink != 1 or target.samefile(source):
            raise unsafe()
        if not overwrite:
            raise _refused()
        try:
            old = load_document(target)
        except Failure:
            raise _refused() from None
        if old.get("generated_by") != f"visualopenfoam {command}" or old.get("schema_version") != VERSION:
            raise _refused()

    sha = hashlib.sha256()
    size = 0
    directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    temporary = ".vof-" + secrets.token_hex(16)
    try:
        handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory)
        renamed = False
        try:
            with os.fdopen(handle, "wb") as stream:
                for block in content:
                    stream.write(block)
                    sha.update(block)
                    size += len(block)
            if previous is None:
                try:
                    os.link(temporary, target.name, src_dir_fd=directory, dst_dir_fd=directory)
                except FileExistsError:
                    raise _refused() from None
            else:
                current = os.stat(target.name, dir_fd=directory, follow_symlinks=False)
                if not os.path.samestat(current, previous) or current.st_ctime_ns != previous.st_ctime_ns:
                    raise _refused()
                os.replace(temporary, target.name, src_dir_fd=directory, dst_dir_fd=directory)
                renamed = True
        finally:
            if not renamed:
                os.unlink(temporary, dir_fd=directory)
    finally:
        os.close(directory)
    return {"name": target.name, "bytes": size, "sha256": sha.hexdigest()}
