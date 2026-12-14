from pathlib import Path


def _find_named(base: Path, name: str, depth: int) -> list[Path]:
    hits: list[Path] = []
    if depth < 0 or not base.is_dir():
        return hits
    try:
        children = [c for c in base.iterdir() if c.is_dir() and not c.is_symlink()]
    except OSError:
        return hits
    for child in children:
        if child.name in ("node_modules", ".git", ".venv"):
            continue
        if child.name == name:
            hits.append(child)
        elif depth > 0:
            hits += _find_named(child, name, depth - 1)
    return hits
