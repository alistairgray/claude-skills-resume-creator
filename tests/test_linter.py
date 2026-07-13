"""Standalone tests for the local, deterministic linter.

Milestone 3: falsify this before wiring it into the Skill. Seeds the two
mechanical failure classes the benchmark measured — em dashes and contracted
contrast frames — plus a clean sample that must pass untouched.
"""

from mcp_server.linter import lint_style


def test_clean_text_has_no_violations():
    text = "Led the rollout of a data governance framework across three teams."
    assert lint_style(text) == []


def test_em_dash_is_flagged_with_line_location():
    text = "Line one is fine.\nLed the rollout — improving turnaround by 40%."
    violations = lint_style(text)
    assert len(violations) == 1
    assert violations[0]["rule_id"] == "no-em-dash"
    assert violations[0]["location"] == "line 2"
    assert "—" in violations[0]["offending_text"]


def test_literal_contrast_frame_is_flagged():
    text = "It's not a small change, it's a complete overhaul of the pipeline."
    violations = lint_style(text)
    assert any(v["rule_id"] == "no-contrast-frame" for v in violations)


def test_contracted_contrast_frames_are_flagged():
    samples = [
        "This isn't about tooling, it's about trust between teams.",
        "The project wasn't a redesign, it's a full replacement.",
        "The role doesn't just require SQL, it's about data storytelling.",
    ]
    for text in samples:
        violations = lint_style(text)
        assert any(v["rule_id"] == "no-contrast-frame" for v in violations), text


def test_multiple_violations_on_different_lines_are_all_reported():
    text = (
        "First line has an em dash — right there.\n"
        "Second line isn't hedged, it's direct.\n"
        "Third line is completely clean."
    )
    violations = lint_style(text)
    rule_ids = sorted(v["rule_id"] for v in violations)
    assert rule_ids == ["no-contrast-frame", "no-em-dash"]
    assert {v["location"] for v in violations} == {"line 1", "line 2"}
