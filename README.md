# Resume tailor

A read-only MCP server over `data_readonly/` (path allow-list, absent write
surface, audit log — milestone 1) plus a Claude Skill at
`.claude/skills/resume-tailor/SKILL.md` that does the tailoring (milestone 2).
See `spec.md` for the full design.

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Before you can exercise `read_resume` / job posting tools for real

Drop your files into the read-only folder (both are gitignored — never committed):

- `data_readonly/resume.docx` — your master resume
- `data_readonly/job_postings/<name>.txt` — one or more job postings

`data_readonly/style_rules.yaml` is already populated from the spec.

## Run the server

```
mcp run mcp_server/server.py
```

## Verify with a raw client (the spec's milestone-1 gate)

```
mcp dev mcp_server/server.py
```

Opens the MCP Inspector in your browser. Call each of the four tools by hand,
try `read_job_posting` with a `../` path to confirm it's rejected, and watch
`logs/audit.log` grow with one JSON line per call.

## Automated tests

```
pytest
```

Covers all three gates (allow-list, no write tools, audit log) without needing
your real resume/postings in place.

## Using the Skill in Claude Code

`.mcp.json` registers this server as a project-scoped MCP server. After
editing it, **restart/reload Claude Code** and approve the one-time workspace
trust prompt — new `.mcp.json` servers aren't picked up mid-session. Once
connected, ask Claude to tailor your resume to a posting in
`data_readonly/job_postings/`; the `resume-tailor` Skill guides the draft.
