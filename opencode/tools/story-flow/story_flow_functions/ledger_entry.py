from typing import Any


def ledger_entry(state: dict[str, Any], op_name: str) -> dict[str, Any] | None:
    return state["operations"].get(op_name)
