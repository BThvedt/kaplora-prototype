"""Breast cancer disease module: receptor subtype derivation.

Pure functions only. Inputs are raw source values (already looked up through
the column map); outputs are derived categories stored in separate columns.
Any logic change bumps SUBTYPE_RULE_VERSION and needs a new dataset load.
"""

import re

SUBTYPE_RULE_VERSION = "1.0.0"

# An IHC score is a lone digit 0-3, e.g. "Score of 3+", "Score 0".
_IHC_SCORE = re.compile(r"(?<!\d)([0-3])(?!\d)")


def _status(raw: str | None) -> str | None:
    """Normalise a Positive/Negative field. Anything else counts as missing."""
    if raw is None:
        return None
    value = raw.strip().lower()
    return value if value in ("positive", "negative") else None


def _ihc_score(raw: str | None) -> int | None:
    """Extract the HER2 IHC score (0-3). Unrecognised text counts as missing."""
    if raw is None:
        return None
    match = _IHC_SCORE.search(raw)
    return int(match.group(1)) if match else None


def _derive_hr(er: str | None, pr: str | None) -> str:
    """HR positive if either receptor is positive; negative only if both are."""
    er_status, pr_status = _status(er), _status(pr)
    if "positive" in (er_status, pr_status):
        return "positive"
    if er_status == "negative" and pr_status == "negative":
        return "negative"
    return "unknown"


def _derive_her2(
    her2_ihc: str | None, her2_ish: str | None, her2_summary: str | None
) -> str:
    """HER2 category: positive, low, zero, or unknown."""
    ihc = _ihc_score(her2_ihc)
    ish = _status(her2_ish)
    summary = _status(her2_summary)

    if ihc == 3:
        return "positive"  # 3+ is positive regardless of ISH
    if ish == "positive":
        return "positive"  # amplified is positive, even if IHC is 0/1+ or missing
    if ihc == 2:
        if ish == "negative":
            return "low"
        # 2+ without ISH: fall back to the summary call, else can't resolve
        return "positive" if summary == "positive" else "unknown"
    if ihc == 1:
        return "low"
    if ihc == 0:
        return "zero"
    # No usable IHC. A negative ISH or summary can't split low from zero.
    return "positive" if summary == "positive" else "unknown"


def derive_subtype(
    er: str | None,
    pr: str | None,
    her2_ihc: str | None,
    her2_ish: str | None,
    her2_summary: str | None,
) -> dict[str, str]:
    """Derive HR status and HER2 category from raw receptor fields."""
    return {
        "hr": _derive_hr(er, pr),
        "her2": _derive_her2(her2_ihc, her2_ish, her2_summary),
    }
