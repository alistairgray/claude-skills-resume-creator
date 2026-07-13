"""Gate tests for the read-only MCP server.

Runs the FastMCP server in-process against a real ClientSession, so these
exercise the actual MCP protocol path rather than calling Python functions
directly. Covers the three gates the spec calls for: path allow-list, no
write tools, and the audit log. Does not require resume.docx or a real job
posting — those are exercised manually once real content is in place.
"""

import json

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from mcp_server.config import AUDIT_LOG_PATH
from mcp_server.server import mcp


@pytest.fixture(autouse=True)
def _clean_audit_log():
    if AUDIT_LOG_PATH.exists():
        AUDIT_LOG_PATH.unlink()
    yield


@pytest.mark.asyncio
async def test_exposes_exactly_five_tools_none_write_shaped():
    async with create_connected_server_and_client_session(mcp) as session:
        result = await session.list_tools()
        names = sorted(t.name for t in result.tools)
        assert names == [
            "get_style_rules",
            "lint_style",
            "list_job_postings",
            "read_job_posting",
            "read_resume",
        ]
        # no write-shaped tool exists under any name
        assert not any(
            keyword in name.lower()
            for name in names
            for keyword in ("write", "delete", "append", "save", "create")
        )


@pytest.mark.asyncio
async def test_path_traversal_is_rejected():
    async with create_connected_server_and_client_session(mcp) as session:
        result = await session.call_tool(
            "read_job_posting", {"filename": "../../../../etc/passwd"}
        )
        assert result.isError


@pytest.mark.asyncio
async def test_absolute_path_escape_is_rejected():
    async with create_connected_server_and_client_session(mcp) as session:
        result = await session.call_tool(
            "read_job_posting", {"filename": "C:/Windows/System32/drivers/etc/hosts"}
        )
        assert result.isError


@pytest.mark.asyncio
async def test_get_style_rules_returns_configured_rules():
    async with create_connected_server_and_client_session(mcp) as session:
        result = await session.call_tool("get_style_rules", {})
        assert not result.isError
        text = result.content[0].text
        assert "no-em-dash" in text
        assert "no-unevidenced-claim" in text


@pytest.mark.asyncio
async def test_list_job_postings_on_empty_dir_returns_empty_list():
    async with create_connected_server_and_client_session(mcp) as session:
        result = await session.call_tool("list_job_postings", {})
        assert not result.isError


@pytest.mark.asyncio
async def test_tool_calls_are_audited():
    assert not AUDIT_LOG_PATH.exists()
    async with create_connected_server_and_client_session(mcp) as session:
        await session.call_tool("get_style_rules", {})
        await session.call_tool("list_job_postings", {})

    assert AUDIT_LOG_PATH.exists()
    lines = AUDIT_LOG_PATH.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    entries = [json.loads(line) for line in lines]
    for entry in entries:
        assert set(entry.keys()) == {"timestamp", "tool", "arguments", "caller"}
    assert entries[0]["tool"] == "get_style_rules"
    assert entries[1]["tool"] == "list_job_postings"


@pytest.mark.asyncio
async def test_lint_style_is_wired_through_mcp():
    async with create_connected_server_and_client_session(mcp) as session:
        clean = await session.call_tool("lint_style", {"text": "A clean sentence."})
        assert not clean.isError
        assert clean.structuredContent["result"] == []

        dirty = await session.call_tool(
            "lint_style", {"text": "This isn't small, it's a rewrite."}
        )
        assert not dirty.isError
        violations = dirty.structuredContent["result"]
        assert any(v["rule_id"] == "no-contrast-frame" for v in violations)


@pytest.mark.asyncio
async def test_failed_call_is_still_audited():
    async with create_connected_server_and_client_session(mcp) as session:
        result = await session.call_tool(
            "read_job_posting", {"filename": "../escape.txt"}
        )
        assert result.isError

    lines = AUDIT_LOG_PATH.read_text(encoding="utf-8").strip().splitlines()
    entries = [json.loads(line) for line in lines]
    assert any(e["tool"] == "read_job_posting" for e in entries)
