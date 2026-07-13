"""Resolves the single allow-listed read-only root for the MCP server."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
READONLY_ROOT = (PROJECT_ROOT / "data_readonly").resolve()
JOB_POSTINGS_DIR = READONLY_ROOT / "job_postings"
STYLE_RULES_PATH = READONLY_ROOT / "style_rules.yaml"
AUDIT_LOG_PATH = PROJECT_ROOT / "logs" / "audit.log"


def find_resume_path() -> Path:
    """Locate the single master resume .docx directly under READONLY_ROOT.

    The resume keeps its own filename (e.g. `Alistair_Gray_CV.docx`) rather
    than a fixed `resume.docx`, so this looks for whichever .docx sits in the
    root — not in job_postings/ — instead of hardcoding a name.
    """
    candidates = sorted(READONLY_ROOT.glob("*.docx"))
    if not candidates:
        raise FileNotFoundError(
            f"No .docx resume found directly under {READONLY_ROOT}"
        )
    if len(candidates) > 1:
        names = ", ".join(p.name for p in candidates)
        raise ValueError(
            f"Expected exactly one resume .docx under {READONLY_ROOT}, found: {names}"
        )
    return candidates[0]


def resolve_within_readonly_root(*parts: str) -> Path:
    """Resolve a path built from `parts` under READONLY_ROOT, rejecting escapes.

    Rejects the result unless it is READONLY_ROOT itself or a descendant of it,
    which blocks `../` traversal and absolute-path escapes regardless of how
    the caller phrased the input.
    """
    candidate = READONLY_ROOT.joinpath(*parts).resolve()
    if not candidate.is_relative_to(READONLY_ROOT):
        raise ValueError(
            f"Path escapes the allow-listed read-only root: {candidate}"
        )
    return candidate
