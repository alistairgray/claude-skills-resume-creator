---
title: Resume tailor — a gated MCP server plus a Claude Skill
audience: A developer learning MCP and Claude Skills by building, using Claude Code as the implementation partner
summary: Build a Skill-led system that tailors a local docx resume to a job posting, lints the result against tone rules, retries up to three times, and escalates to a human — with all file reads gated through a read-only MCP server and all writes performed only by Claude itself.
prerequisites: [Python 3.11+, Claude Code (or Claude Desktop) installed, a master resume as .docx, basic familiarity with one prior MCP integration]
related: [benchmark-report-hager-tailoring.md, MCP specification, Claude Agent Skills documentation, alistairgray/content-engine]
last_reviewed: 2026-07-13
---

# Resume tailor — Skill + MCP spec

Here you will find everything needed to build the resume tailor system designed in the preceding brainstorm: what each part does, how data is allowed to flow, which gates enforce safety, and in what order to build it. The ordering matters because each milestone isolates one new concept — MCP, then drafting, then linting, then retry/escalation — so that when something breaks, you know which layer broke.

## What you are building

A pipeline that reads your master resume and a job posting from a local read-only folder, drafts a tailored resume, checks the draft against your tone rules, and delivers a final docx. The learning goals are explicit and rank above the artifact itself:

1. **MCP** — build and consume your own server, not just a pre-built one.
2. **Agent orchestration via a Claude Skill** — the editorial judgment, the draft→lint→retry loop, and the escalation protocol all live as prose instructions in `SKILL.md` that Claude follows conversationally. There is no separate Python state machine and no LLM API call outside the Claude session you're already in — this was a deliberate pivot away from an earlier LangGraph design, which needed a pay-per-token `ANTHROPIC_API_KEY` to run autonomously. Checked and ruled out as "free" alternatives: Claude Code CLI headless mode and the Claude Agent SDK (both still require API billing) and MCP sampling (server asks client for a completion) — Claude Desktop doesn't implement sampling, and it's being deprecated in the MCP spec itself anyway. Modeled on [alistairgray/content-engine](https://github.com/alistairgray/content-engine): an MCP server with a local deterministic linter tool, plus a Skill carrying the editorial layer.
3. **Permission boundaries** — read-only enforced structurally, not by convention.

## Architecture

Claude — via Claude Code or Claude Desktop, whichever is connected — is the only agent and the only MCP client there is. The Skill governs what it does; the MCP server governs what it's allowed to touch. Two folders sit on disk.

| Component | Role | Tool access |
|---|---|---|
| Claude, guided by the Skill | Drafts, self-checks the LLM-judged rules, calls the lint tool, decides on retries, presents the escalation digest | Calls the MCP server directly; never writes through it |
| MCP server | Exposes read-only resource tools over an allow-listed folder, plus one pure computational lint tool; appends every call to an audit log | Local filesystem, read-only (the lint tool takes text in, computes, touches no files) |

Data flows in exactly two directions, and they never share a path:

- **Read path (one-way, upward):** `local files → MCP server → Claude`. The server exposes no write tool, so this path cannot be reversed even by a misbehaving prompt injection in a job posting file.
- **Write path (one-way, downward):** `Claude → file creation → outputs folder`. The MCP server never sees a write request, and the outputs folder is disjoint from the read-only folder, so the master resume is never a write target.

Keep these paths disjoint. The moment the MCP server gains a write tool "for convenience", the read-only guarantee becomes a promise instead of a property, and the whole learning objective around permission boundaries is lost.

There is no separate "tool broker" component: with only one MCP client in the whole system, the earlier open question about verifying coordinator-only callers is moot by construction — there's no other caller to police.

## The MCP server

Build this first and keep its surface minimal, because a small surface makes the protocol itself the thing you learn rather than the tooling around it. Expose exactly five tools:

- `read_resume()` — returns the master resume content extracted from the docx.
- `list_job_postings()` / `read_job_posting(filename)` — job ads live as files you drop into the read-only folder, which keeps the whole system offline and avoids scraping as a distraction.
- `get_style_rules()` — serves the linter's rules from a file rather than a hardcoded prompt, so you can edit rules between runs without touching code. This is also what makes the human-escalation loop useful: fix the rules, resume the run.
- `lint_style(text)` — the local, deterministic half of the linter (milestone 3). Pure computation: text in, structured report out, no filesystem access. It doesn't touch the allow-list because it never opens a path, but its calls are still audited like everything else.

Enforce three gates inside the server, in this order of importance:

1. **Path allow-list.** Resolve every requested path and refuse anything outside the single configured read folder. Do this even though only read tools exist, because path traversal through a read tool still leaks files you did not intend to expose.
2. **No write tools.** Not "writes disabled" — absent. An absent capability cannot be re-enabled by a prompt injection in a job posting file.
3. **Audit log.** Append every tool call (timestamp, tool, arguments, caller) to a local log. The log is how you debug the system you are about to build.

## The Skill and the workflow

There's no LangGraph state machine — the draft→lint→retry→escalate protocol lives as prose in `.claude/skills/resume-tailor/SKILL.md`, which Claude follows conversationally each time it's invoked. Claude plays every role itself: it drafts, it self-checks the two LLM-judged rules, it calls `lint_style` for the two mechanical rules, and it decides whether to retry or escalate. This still needs to track state across a run — attempt number, the current draft, the latest violation report — but that state now lives in the conversation/Skill run rather than in a graph object.

The control flow the Skill describes:

1. Read resume + posting via the MCP server.
2. Draft.
3. Lint: call `lint_style` for the mechanical rules, and self-check the two LLM-judged rules against the same rules text. The result is a **structured report** (rule id, offending text, location), not a bare pass/fail, because structured feedback is what makes retries converge instead of producing three near-identical failures. The linter's contract includes an explicit **scope**: it lints resume body text only, never titles, filenames or harness metadata. The benchmark run proved why this matters — attempt 1 failed both governed drafts on em dashes that sat in the test harness's own headers; without a scope rule, non-content flags burn retries and falsely escalate to the human.
4. Clean report → present the final draft (Claude writes it out itself; not through MCP). Violations → increment the quality-failure count and redraft **with the violation report included as input**.
5. Quality-failure count reaches 3 → escalate to human.

**Parallel angles.** When a posting spans distinct competency clusters, draft two differently-angled versions instead of retrying one angle serially. The benchmark's Hager posting spans data architecture and change management; the two governed drafts targeted one cluster each and both passed lint. Two clean drafts with different emphases give the human a real choice at review time, while three failure reports on one angle hand them a salvage job.

Track infrastructure failures (MCP tool-call errors, timeouts) on a **separate count with a separate escalation message**, because three tone violations mean "the rules and the drafts disagree" while three file-read failures mean "the plumbing is broken" — the human needs to know which problem they are being handed.

### Human escalation

On the third quality failure, stop and present: the best draft so far, the diff of remaining violations against the rules, and the attempt history. A digest is more actionable than three raw drafts. The human then chooses one of two exits:

- **Resume:** edit `style_rules` in the read-only folder (or the draft itself) and re-enter the loop with counters reset. This path is the architecturally interesting one — the whole read pipeline picks up the rule change on the next `get_style_rules()` call with no redeploy.
- **Terminate:** accept a draft manually; Claude writes it out and ends the run.

## Linter rules — initial set

Ship `style_rules.yaml` in the read-only folder with the three rules from the brainstorm, structured so the linter can cite them:

```yaml
rules:
  - id: no-em-dash
    description: Em dashes are banned in resume body text; restructure the sentence.
    scope: resume_body_only
  - id: no-contrast-frame
    description: >-
      Ban the "it's not X, it's Y" construction and close variants,
      including contracted forms (isn't / wasn't / doesn't just).
      Regex catches the literal cases; the LLM linter is the backstop,
      because the benchmark measured regex recall at 1 of 3 on this rule.
  - id: tone-of-voice
    description: Confident and concrete; no hedging filler, no superlatives without evidence.
  - id: no-unevidenced-claim
    description: >-
      Every capability claim must trace to a line in the master resume.
      LLM-judged only, no regex form exists. Added because the benchmark's
      ungoverned draft drifted toward fabricated SAP/MES familiarity when
      the posting demanded expertise the resume does not contain.
```

<!-- TODO: confirm — the tone-of-voice rule needs your own definition; the two pattern rules are mechanical (enforced by lint_style's regex), but tone is a judgment Claude must be taught with examples from your writing. -->

## Repository layout

```
resume-tailor/
├── mcp_server/                       # the MCP server (read tools + lint_style)
├── .claude/skills/resume-tailor/     # SKILL.md — the editorial/workflow layer
├── .mcp.json                         # registers the server for Claude Code
├── data_readonly/                    # resume.docx, job ads, style_rules.yaml
├── outputs/                          # written only by Claude, never through MCP
└── logs/                             # audit log
```

## Build order

Hand these to Claude Code as sequential milestones. Resist merging them — each one isolates the layer you are learning, and merged milestones produce merged failure modes.

1. **MCP server alone.** Read tools, allow-list, audit log. Verify with a raw client before any Skill exists, so protocol bugs surface without agent noise.
2. **Single-agent tailor.** The Skill, drafting only, no lint tool wired in yet. Proves the read path end to end.
3. **`lint_style` as a pure MCP tool.** Text in, structured report out. Test it standalone against known-bad samples before wiring it into the Skill, because a linter you have not falsified will pass everything. Seed em dashes and contracted contrast frames ("isn't about X, it's about Y") — the two mechanical failure classes the benchmark measured (a scope bug and a regex recall gap). The third benchmark failure class, unevidenced capability claims, has no regex form; it's verified separately once the Skill's self-check is wired in at milestone 4.
4. **Wire the retry loop into the Skill.** Draft → `lint_style` → retry (≤3, violations fed back in) → parallel angles when clusters diverge.
5. **Human escalation.** The digest, both exit paths, written into the Skill's instructions.
6. **Hardening.** A dry-run note on `lint_style`, real tone-of-voice examples from your own writing once available.

## Open decisions carried from the design session

Resolved during milestones 4-5, in `SKILL.md`:
- **Escalation digest format**: best draft (fewest violations) + violation diff against the actual rule text + attempt history (per-attempt violation counts and what changed). Two clean parallel drafts is the presentation when angles both pass, not an escalation case.
- **Counter reset on resume**: full reset — both quality and infrastructure counts go to zero. A human edit (to the rules or the draft) is a fresh start; carrying a stale partial count across it added complexity without a clear benefit for a learning project.
- **Parallel angles**: conditional, not automatic — only when the posting's requirements cluster into distinct competency domains with comparable emphasis. Forcing a split on every posting produced thinner drafts in cases without a real cluster.

Still open:
- Whether the linter eventually gets promoted to its own standalone MCP server (`check_tone(text)`) that other projects can call — deferred; it is a natural v2 once this v1 works.
- Real tone-of-voice examples from the user's own writing (still generic in the Skill; see milestone 6).

## Validation status

A simulated end-to-end run against a real job posting (Hager Group, digitalization) was executed on 2026-07-13, with all four drafts measured by a working Python prototype of the mechanical rules. Ungoverned drafts failed with 23 and 20 violations; governed drafts passed on attempt 2. Full drafts, linter output and findings live in `benchmark-report-hager-tailoring.md`. Four findings from that run are already folded into this spec: the linter scope contract, contracted contrast-frame patterns, the `no-unevidenced-claim` rule, and the parallel-angles coordinator strategy.

## What you can do next

You now have a complete, gated architecture, a build order that isolates each learning goal, and a benchmark that has already falsified the first version of the linter. Open this spec in Claude Code, start with milestone 1, and treat the audit log as your first debugging tool rather than your last. Ready to begin? Head to the MCP server SDK docs and the Claude Agent Skills documentation, then hand milestone 1 to Claude Code.