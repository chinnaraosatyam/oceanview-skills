import re


def normalize_key(raw: str) -> str | None:
    match = re.search(r"([A-Za-z][A-Za-z0-9]+)\s*-\s*(\d+)", raw)
    return f"{match.group(1).upper()}-{match.group(2)}" if match else None
