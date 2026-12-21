import json
import re
from typing import Any


def adf_markdown(value: Any) -> str:
    """Render common ADF nodes; retain unsupported nodes as compact JSON."""
    if value is None:
        return "Not provided"
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    kind = value.get("type")
    if kind == "text" and isinstance(value.get("text"), str):
        text = value["text"]
        marks = value.get("marks", [])
        if not isinstance(marks, list):
            return json.dumps(value, ensure_ascii=False, sort_keys=True)
        for mark in marks:
            if not isinstance(mark, dict):
                return json.dumps(value, ensure_ascii=False, sort_keys=True)
            mark_type = mark.get("type")
            if mark_type == "link" and isinstance(mark.get("attrs"), dict) and isinstance(mark["attrs"].get("href"), str):
                text = f"{text} ({mark['attrs']['href']})"
            elif mark_type == "strong":
                text = f"**{text}**"
            elif mark_type == "em":
                text = f"*{text}*"
            elif mark_type == "code":
                text = f"`{text}`"
            else:
                return json.dumps(value, ensure_ascii=False, sort_keys=True)
        return text
    if kind == "hardBreak":
        return "\n"
    if kind in ("inlineCard", "blockCard") and isinstance(value.get("attrs"), dict):
        url = value["attrs"].get("url")
        if isinstance(url, str):
            return url
    children = value.get("content", [])
    if not isinstance(children, list):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if kind in ("doc", "blockquote", "panel"):
        return "\n\n".join(adf_markdown(child) for child in children)
    if kind in ("paragraph", "heading"):
        text = "".join(adf_markdown(child) for child in children)
        if kind == "heading":
            attrs = value.get("attrs")
            level = attrs.get("level", 1) if isinstance(attrs, dict) else 1
            return f"{'#' * min(max(level, 1), 6)} {text}" if isinstance(level, int) else text
        return text
    if kind in ("bulletList", "orderedList"):
        return "\n".join(f"{'- ' if kind == 'bulletList' else str(i) + '. '}{adf_markdown(child)}"
                         for i, child in enumerate(children, 1))
    if kind == "listItem":
        return "\n  ".join(adf_markdown(child) for child in children)
    if kind == "codeBlock":
        content = "".join(adf_markdown(child) for child in children)
        fence = "`" * max(3, max((len(x) for x in re.findall(r"`+", content)), default=0) + 1)
        return f"{fence}\n{content}\n{fence}"
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
