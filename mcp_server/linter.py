"""Deterministic, regex-based checks for the two mechanical style rules.

The other two rules in style_rules.yaml (tone-of-voice, no-unevidenced-claim)
are LLM-judged only and have no regex form — they aren't checked here. Callers
are responsible for scoping `text` to resume body content before calling
this; detecting which lines are titles/headers vs. body is the caller's job,
not this function's — the benchmark's scope bug came from skipping that step.
"""

import re

EM_DASH = "—"

# Catches "it's not X, it's Y" and contracted variants (isn't/wasn't/doesn't
# just), within a single line, allowing anything short between the two halves.
CONTRAST_FRAME = re.compile(
    r"\b(it'?s not|isn'?t|wasn'?t|doesn'?t just)\b[^.?!\n]*?\b(it'?s|it is)\b",
    re.IGNORECASE,
)


def lint_style(text: str) -> list[dict]:
    """Return a list of {rule_id, offending_text, location} violations."""
    violations = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if EM_DASH in line:
            violations.append(
                {
                    "rule_id": "no-em-dash",
                    "offending_text": line.strip(),
                    "location": f"line {lineno}",
                }
            )
        match = CONTRAST_FRAME.search(line)
        if match:
            violations.append(
                {
                    "rule_id": "no-contrast-frame",
                    "offending_text": match.group(0),
                    "location": f"line {lineno}",
                }
            )
    return violations
