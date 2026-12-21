from typing import Any

from .cli_error import CliError


def plain_adf_comment(body: Any) -> str:
    """Decode only plain-text ADF; unknown structures cannot prove uniqueness."""
    if isinstance(body, str):
        return body
    if not isinstance(body, dict) or body.get("type") != "doc" or not isinstance(body.get("content"), list):
        raise CliError("cannot safely compare an existing Jira comment", 4)
    paragraphs = []
    for paragraph in body["content"]:
        if not isinstance(paragraph, dict) or paragraph.get("type") != "paragraph":
            raise CliError("cannot safely compare rich Jira comments", 4)
        content = paragraph.get("content", [])
        if not isinstance(content, list):
            raise CliError("cannot safely compare an existing Jira comment", 4)
        parts = []
        for node in content:
            if not isinstance(node, dict):
                raise CliError("cannot safely compare an existing Jira comment", 4)
            if node.get("type") == "text" and isinstance(node.get("text"), str) and not node.get("marks"):
                parts.append(node["text"])
            elif node.get("type") == "hardBreak":
                parts.append("\n")
            else:
                raise CliError("cannot safely compare rich Jira comments", 4)
        paragraphs.append("".join(parts))
    return "\n".join(paragraphs)
