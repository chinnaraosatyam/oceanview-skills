from typing import Any


def jira_field_name(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("name") or value.get("key") or "Not provided")
    return str(value) if value is not None else "Not provided"
