import re


def comment_fingerprint(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()[:120]
