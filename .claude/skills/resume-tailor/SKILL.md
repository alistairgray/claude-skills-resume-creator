---
name: resume-tailor
description: Draft a version of the user's master resume tailored to a specific job posting, lint it against the project's style rules, and retry up to three times before escalating to the user. Trigger when the user asks to tailor, adapt, customize, or rewrite their resume for a job posting or application.
allowed-tools: mcp__resume-tailor__read_resume mcp__resume-tailor__list_job_postings mcp__resume-tailor__read_job_posting mcp__resume-tailor__get_style_rules mcp__resume-tailor__lint_style
---

# Resume tailor

Status: milestone 5 (retry loop, parallel angles, and human escalation all
wired in).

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

Track, for this angle: an **attempt history** (every attempt's draft and its
violation report, oldest first — not just the latest one, since the
escalation digest below needs all of it), a quality-failure count, and a
separate infrastructure-failure count (MCP tool errors/timeouts — not the
same thing as a lint violation; see below).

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
  choice), and ask which one (if either) they want written out. Then follow
  **Writing the final file** below.
- If any angle escalated (quality or infrastructure failures reached 3):
  present the **escalation digest** below for that angle instead of a raw
  dump of drafts.

### Escalation digest

A digest is more actionable than three raw drafts. For a quality escalation,
present:

1. **Best draft so far** — from the attempt history, the draft with the
   fewest violations; if tied, the most recent one. Show it in full.
2. **Violation diff** — the best draft's remaining violations
   (`rule_id` / `offending_text` / `location`), read against the actual rule
   text from `get_style_rules` so the user can see exactly what's disputed
   and why, not just a rule id.
3. **Attempt history** — one line per attempt: attempt number, violation
   count, and a short note on what changed from the previous attempt. This
   shows the user whether retries were converging or stuck on the same
   issue.

For an infrastructure escalation, present instead: which tool call(s) failed,
how many times, and the raw error — this is a plumbing problem, not a
tone disagreement, and the digest should read that way.

Then ask the user to choose one of two exits:

- **Resume.** The user edits `style_rules.yaml` in `data_readonly/` (to
  relax or clarify a disputed rule) and/or edits the draft text directly,
  then tells you to resume. Re-enter the draft/lint/retry loop for this
  angle only, with **both the quality and infrastructure counts reset to
  zero** — a human edit is a fresh start, not a continuation, so a stale
  partial count from before the edit shouldn't carry over. Call
  `get_style_rules` again before redrafting; it picks up the edit with no
  redeploy. If the user edited the draft text itself rather than the rules,
  treat their edited text as attempt 1 and lint it directly instead of
  generating a new draft from scratch — they've already done the drafting
  work for this round.
- **Terminate.** The user accepts a draft as-is (the best one, or their own
  hand-edited version). Follow **Writing the final file** below with it,
  and end the run for this angle.

## Writing the final file

Once the user has accepted a draft (clean pass or a manual terminate), write
it to `outputs/` yourself as a normal file-creation action — never through
the MCP server, which has no write tool at all. Plain text or Markdown
(`outputs/<posting-name>-<angle>.md`) is enough by default; producing a
`.docx` that matches the master resume's formatting is a nice-to-have, not
a requirement (see milestone 6 hardening in `spec.md` if you want it).
