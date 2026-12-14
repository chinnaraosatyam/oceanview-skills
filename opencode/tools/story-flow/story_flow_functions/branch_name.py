import re

from .cli_error import CliError

FILLER_WORDS = {"the", "a", "an", "for", "to", "and", "of", "in", "on", "with", "or", "be", "is"}


def branch_name(key: str, summary: str) -> str:
    words = [w for w in re.split(r"[^a-z0-9]+", summary.lower()) if w and w not in FILLER_WORDS]
    prefix = f"feature/{key}-"
    chosen: list[str] = []
    for word in words[:5]:
        if len(prefix + "-".join([*chosen, word])) > 50:
            break
        chosen.append(word)
    if len(chosen) < 2 and len(words) >= 2:
        raise CliError("summary too long to build a 2-word branch name; ask the user", 3)
    return (prefix + "-".join(chosen)).rstrip("-")
