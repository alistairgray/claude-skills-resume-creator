---
name: resume-tailor
description: Draft a version of the user's master resume tailored to a specific job posting, reading both through the resume-tailor MCP server's read-only tools. Trigger when the user asks to tailor, adapt, customize, or rewrite their resume for a job posting or application.
allowed-tools: mcp__resume-tailor__read_resume mcp__resume-tailor__list_job_postings mcp__resume-tailor__read_job_posting
---

# Resume tailor

Status: milestone 2 (drafting only). There is no lint step or retry loop yet —
those land in milestones 3-5 of `spec.md` and will extend this file.

## Steps

1. Call `read_resume` to get the master resume text.
2. Call `list_job_postings`. If the user named a specific posting, call
   `read_job_posting` for it. If they didn't and there's exactly one posting,
   use that one. If there's more than one and they haven't said which, ask.
3. Draft a tailored version of the resume:
   - Reorder and reweight the master resume's *existing* content toward what
     the posting emphasizes. Do not invent tools, employers, titles, metrics,
     or capabilities that aren't already in the master resume — every claim in
     the draft must trace back to a line in it. This is the project's
     `no-unevidenced-claim` rule; it's your responsibility to self-enforce it
     at this milestone, since the automated linter doesn't exist yet.
   - Tone: confident and concrete. No hedging filler ("may have exposure to",
     "familiar with"), no unearned superlatives ("world-class", "passionate"),
     no em dashes in the body text. This baseline is generic for now — see
     `spec.md`'s open decisions for refining it with the user's own examples.
4. Present the draft as plain text in your reply. Don't write it to
   `outputs/` yet — that's deliberately out of scope until the retry/escalation
   milestones land, and even then the write happens as a normal file-creation
   action, never through the MCP server.
