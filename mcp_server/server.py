"""MCP server over the resume tailor's data_readonly/ folder.

Exposes five tools: read_resume, list_job_postings, read_job_posting,
get_style_rules (file access, allow-listed), and lint_style (pure
computation, no filesystem access). No write tool exists anywhere in this
module — that capability is absent, not merely disabled. Every tool call is
logged to logs/audit.log before it does anything else.
"""

import docx
import yaml
from mcp.server.fastmcp import Context, FastMCP

from mcp_server import audit
from mcp_server.config import (
    JOB_POSTINGS_DIR,
    STYLE_RULES_PATH,
    find_resume_path,
    resolve_within_readonly_root,
)
from mcp_server.linter import lint_style as _lint_style

mcp = FastMCP("resume-tailor")


def _caller_id(ctx: Context) -> str:
    return ctx.client_id or "local"


@mcp.tool()
def read_resume(ctx: Context) -> str:
    """Return the master resume content extracted from the docx."""
    audit.record("read_resume", {}, _caller_id(ctx))
    path = find_resume_path()
    document = docx.Document(path)
    return "\n".join(paragraph.text for paragraph in document.paragraphs)


@mcp.tool()
def list_job_postings(ctx: Context) -> list[str]:
    """List the filenames of job postings available in the read-only folder."""
    audit.record("list_job_postings", {}, _caller_id(ctx))
    if not JOB_POSTINGS_DIR.is_dir():
        return []
    return sorted(
        p.name
        for p in JOB_POSTINGS_DIR.iterdir()
        if p.is_file() and not p.name.startswith(".")
    )


@mcp.tool()
def read_job_posting(filename: str, ctx: Context) -> str:
    """Return the text content of a single job posting by filename."""
    audit.record("read_job_posting", {"filename": filename}, _caller_id(ctx))
    path = resolve_within_readonly_root("job_postings", filename)
    if not path.is_file():
        raise FileNotFoundError(f"Job posting not found: {filename}")
    return path.read_text(encoding="utf-8")


@mcp.tool()
def get_style_rules(ctx: Context) -> str:
    """Return the linter's style rules, served from file rather than hardcoded."""
    audit.record("get_style_rules", {}, _caller_id(ctx))
    path = resolve_within_readonly_root(STYLE_RULES_PATH.name)
    if not path.is_file():
        raise FileNotFoundError(f"Style rules not found at {path}")
    text = path.read_text(encoding="utf-8")
    yaml.safe_load(text)  # fail fast on malformed YAML rather than serving garbage
    return text


@mcp.tool()
def lint_style(text: str, ctx: Context) -> list[dict]:
    """Run the deterministic mechanical checks (no-em-dash, no-contrast-frame).

    Pure computation, no filesystem access. `text` should already be scoped
    to resume body content — excluding titles/headers is the caller's job.
    """
    audit.record("lint_style", {"text_length": len(text)}, _caller_id(ctx))
    return _lint_style(text)


if __name__ == "__main__":
    mcp.run()
