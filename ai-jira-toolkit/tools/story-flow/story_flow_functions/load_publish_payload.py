import json
from typing import Any

from .cli_error import CliError


def load_publish_payload(data: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(data)
        commit, push = payload["commit"], payload["push"]
        message, files, branch = commit["message"], commit["files"], push["branch"]
    except (ValueError, KeyError, TypeError) as exc:
        raise CliError(f"publish payload must be JSON with commit.message, commit.files, push.branch: {exc}", 2) from exc
    if not isinstance(message, str) or not message.strip():
        raise CliError("commit message is empty", 2)
    if not isinstance(files, list) or not files or not all(isinstance(f, str) and f for f in files):
        raise CliError("commit.files must be a non-empty list of paths", 2)
    return payload
