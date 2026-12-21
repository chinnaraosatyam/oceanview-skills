import subprocess
from pathlib import Path


def git_bytes(repo: Path, *args: str, timeout: int = 60) -> subprocess.CompletedProcess[bytes]:
    """Read exact Git output bytes for staged paths and file content."""
    command = ["git", *args]
    try:
        return subprocess.run(command, cwd=repo, capture_output=True, timeout=timeout, check=False)
    except FileNotFoundError:
        return subprocess.CompletedProcess(command, 127, b"", b"git: command not found")
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, b"", b"git: timed out")
