import re

from .sha256_bytes import sha256_bytes


def failure_signature(op_name: str, error: str) -> str:
    normalized = re.sub(r"[0-9a-f]{7,40}|\d+", "#", error.strip().lower())
    normalized = re.sub(r"\s+", " ", normalized)
    return sha256_bytes(f"{op_name}|{normalized}".encode())[:16]
