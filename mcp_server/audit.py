"""Append-only audit log for every MCP tool call."""

import json
from datetime import datetime, timezone

from mcp_server.config import AUDIT_LOG_PATH


def record(tool: str, arguments: dict, caller: str) -> None:
    """Append one JSON line describing a tool call to the audit log."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": tool,
        "arguments": arguments,
        "caller": caller,
    }
    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with AUDIT_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
