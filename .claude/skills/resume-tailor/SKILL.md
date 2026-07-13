---
name: resume-tailor
description: Draft a version of the user's master resume tailored to a specific job posting, lint it against the project's style rules, and retry up to three times before escalating to the user. Trigger when the user asks to tailor, adapt, customize, or rewrite their resume for a job posting or application.
allowed-tools: mcp__resume-tailor__read_resume mcp__resume-tailor__list_job_postings mcp__resume-tailor__read_job_posting mcp__resume-tailor__get_style_rules mcp__resume-tailor__lint_style
---

# Resume tailor

Status: milestone 4 (retry loop + parallel angles wired in). Human escalation
is still a stub here — the full digest format lands in milestone 5.

## Setup

1. Call `read_resume` to get the master resume text.
2. Call `list_job_postings`. If the user named a specific posting, call
   `read_job_posting` for it. If they didn't and there's exactly one posting,
   use that one. If there's more than one and they haven't said which, ask.
3. Call `get_style_rules` and keep the rules in mind for every draft below.

## Decide: one angle or parallel angles

Read the posting's core requirements. If they cluster into two clearly
separable competency domains with comparable emphasis (e.g. "data
architecture" and "change management" in the Hager benchmark posting) —
run **two independent draft/lint/retry loops** below, one per angle, each
targeting its cluster. Otherwise run **one** loop. Don't force a split when
the posting doesn't have one; a single strong draft beats two thin ones.

## Draft/lint/retry loop (run once per angle)

Track, for this angle: the attempt number, the current draft, the latest
violation report, a quality-failure count, and a separate infrastructure-
failure count (MCP tool errors/timeouts — not the same thing as a lint
violation; see below).

1. **Draft.** Reorder and reweight the master resume's *existing* content
   toward what this angle of the posting emphasizes. Do not invent tools,
   employers, titles, metrics, or capabilities that aren't already in the
   master resume — every claim in the draft must trace back to a line in it
   (`no-unevidenced-claim`). Tone: confident and concrete, no hedging filler
   ("may have exposure to", "familiar with"), no unearned superlatives
   ("world-class", "passionate"), no em dashes in body text. On a retry
   (attempt 2 or 3), the violation report from the previous attempt is part
   of your input — fix exactly what it flagged rather than rewriting from
   scratch.
2. **Lint.** Call `lint_style` with only the draft's prose/bullet lines —
   exclude the name/contact header, section headings (e.g. "PROFESSIONAL
   EXPERIENCE"), and each role's title/company/date header line. This is the
   linter's scope contract: resume body text only, never titles, filenames,
   or metadata. Feeding header lines into `lint_style` is exactly the scope
   bug the benchmark caught — attempt 1 failed on em dashes that sat in the
   test harness's own headers, not the resume body.
   Then self-check the two LLM-judged rules yourself against the rules text
   from `get_style_rules` — `tone-of-voice` and `no-unevidenced-claim` have
   no regex form, so this is your judgment call, not `lint_style`'s.
   Combine both into one structured report: `{rule_id, offending_text,
   location}` per violation.
3. **Branch on the report.**
   - Clean → this angle is done. Keep the draft for the presentation step
     below.
   - Violations, and quality-failure count < 3 → increment the quality-
     failure count, go back to step 1 with the violation report as input.
   - Violations, and quality-failure count == 3 → stop this angle. It
     escalates (see below).
4. **If an MCP tool call itself fails** (error/timeout on any tool, not a
   lint violation) → increment the *infrastructure*-failure count instead of
   the quality one. At 3, stop this angle and escalate with an
   infrastructure-failure message — "three tone violations" and "three
   failed reads" are different problems and the user needs to know which one
   they're being handed.

## Presenting results

- If every angle finished clean: present all of them as plain text in your
  reply (two clean drafts with different emphases give the user a real
  choice). Don't write to `outputs/` yet — milestone 5 will cover when and
  how that happens, and even then it's a normal file-creation action, never
  through the MCP server.
- If any angle escalated: for now, present its last draft and its final
  violation report (or infrastructure-failure message) as-is, and tell the
  user this is a stopgap — the full escalation digest (best draft, violation
  diff, attempt history, resume/terminate choice) is milestone 5, not yet
  built.
