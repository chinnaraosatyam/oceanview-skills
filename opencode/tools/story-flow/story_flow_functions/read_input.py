import sys
from pathlib import Path


def read_input(file: str | None) -> bytes:
    if not file or file == "-":
        return sys.stdin.buffer.read()
    return Path(file).read_bytes()
