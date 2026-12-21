import re


def classify_failure(error: str) -> str:
    text = error.lower()
    if re.search(r"\b(401|403)\b|unauthori[sz]ed|authenticat|forbidden|bad credentials|token|sign in|login", text):
        return "auth"
    if re.search(r"non-fast-forward|\[rejected\]|already exists|conflict|protected branch|fetch first|duplicate", text):
        return "conflict"
    if re.search(r"timed? ?out|timeout|connection (reset|refused)|temporar|\b(429|502|503|504)\b|rate limit|could not resolve host|network", text):
        return "transient"
    if re.search(r"\b(400|404|422)\b|invalid|required|not found|no such|validation", text):
        return "validation"
    return "unknown"
