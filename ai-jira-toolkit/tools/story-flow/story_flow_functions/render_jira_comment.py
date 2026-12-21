from typing import Any

from .cli_error import CliError


def render_jira_comment(state: dict[str, Any]) -> str:
    """Draft a comment from recorded state; never infer missing results."""
    pr_url = state.get("pr_url")
    if not isinstance(pr_url, str) or not pr_url.strip():
        raise CliError("PR URL is not recorded; cannot draft the Jira comment", 3)
    subtask_op = state["operations"].get("subtasks.create", {})
    subtasks = subtask_op.get("ref") if subtask_op.get("status") == "done" else None
    lines = [f"PR: {pr_url}", f"Branch: {state.get('feature_branch') or 'Not recorded'}",
             f"Subtasks: {subtasks or 'Not recorded'}", "", "Checks:"]
    if state["checks"]:
        for package, check in sorted(state["checks"].items()):
            lines.append(f"- {package}: {check.get('result', 'Not recorded')}")
    else:
        lines.append("- Not recorded")
    lines.extend(["", "Reviews:"])
    if state["reviews"]:
        for review in sorted(state["reviews"], key=lambda row: row["round"]):
            lines.append(f"- Round {review['round']}: findings {review['findings']} (high/medium/low); "
                         f"fixed {review.get('fixed') or 'Not recorded'}; checks {review.get('checks') or 'Not recorded'}")
    else:
        lines.append("- Not recorded")
    lines.extend(["", "Open items:"])
    lines.extend(f"- {item}" for item in state["open_items"])
    if not state["open_items"]:
        lines.append("- None recorded")
    return "\n".join(lines) + "\n"
