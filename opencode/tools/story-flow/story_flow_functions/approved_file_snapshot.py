from pathlib import Path

from .cli_error import CliError
from .sha256_bytes import sha256_bytes


def approved_file_snapshot(repo: Path, files: list[str]) -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for file in files:
        rel = Path(file)
        if rel.is_absolute() or ".." in rel.parts:
            raise CliError(f"file not allowed in commit: {file}", 4)
        path = repo / rel
        if path.is_symlink():
            raise CliError(f"cannot commit symlink: {file}", 4)
        if path.exists():
            snapshot[file] = {"sha256": sha256_bytes(path.read_bytes()), "mode": oct(path.stat().st_mode & 0o777), "type": "file"}
        else:
            snapshot[file] = {"type": "missing"}
    return snapshot
