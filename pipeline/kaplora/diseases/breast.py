"""Breast cancer disease module: receptor subtype derivation and the
advanced-disease anchor day.

Pure functions only. Inputs are raw source values (already looked up through
the column map); outputs are derived categories stored in separate columns.
Any logic change bumps SUBTYPE_RULE_VERSION (subtype) or
ADVANCED_DISEASE_RULE_VERSION (anchor day) and needs a new dataset load.

breast-subtype-v2: receptor fields are read with GENIE BPC's documented
wording ("Positive/elevated", "Negative not amplified", ...) as well as the
bare words. The list is exact: wording not on it counts as missing, so new
source wording shows up as "unknown" (and in the load's QA report) instead
of being guessed at.
"""

import re

from kaplora.diseases.breast_endocrine import (  # part of this disease module
    ENDOCRINE_CLASSES,
    ENDOCRINE_RESISTANCE_RULE_VERSION,
    endocrine_resistance,
)
from kaplora.diseases.breast_menopausal import (  # part of this disease module
    CHEMOTHERAPY_CLASSES,
    MENOPAUSAL_RULE_VERSION,
    POSTMENOPAUSAL_AGE,
    PREMENOPAUSAL_AGE,
    SUPPRESSION_RECENT_DAYS,
    menopausal_status,
)
from kaplora.timeline import DecisionContext

SUBTYPE_RULE_VERSION = "breast-subtype-v2"
ADVANCED_DISEASE_RULE_VERSION = "adv-v1"

# Tumor markers read for the trend before a decision, in order of preference
# (GENIE's tm_type wording). VERIFY the order.
TUMOR_MARKERS = ("CA15-3", "CA2729", "CEA")

# Versions of the rules behind decision_features, recorded with each load.
FEATURE_RULE_VERSIONS = {
    "endocrine_resistance": ENDOCRINE_RESISTANCE_RULE_VERSION,
    "menopausal": MENOPAUSAL_RULE_VERSION,
}

__all__ = [
    "ADVANCED_DISEASE_RULE_VERSION", "CHEMOTHERAPY_CLASSES", "ENDOCRINE_CLASSES",
    "ENDOCRINE_RESISTANCE_RULE_VERSION", "FEATURE_RULE_VERSIONS", "MENOPAUSAL_RULE_VERSION",
    "POSTMENOPAUSAL_AGE", "PREMENOPAUSAL_AGE", "SUBTYPE_RULE_VERSION", "SUPPRESSION_RECENT_DAYS",
    "TUMOR_MARKERS", "VISCERAL_SITES", "advanced_disease_day", "decision_features",
    "decision_subtype", "derive_subtype", "endocrine_resistance", "menopausal_status",
]

_DAYS_PER_YEAR = 365.25


def decision_features(ctx: DecisionContext) -> dict:
    """Disease-specific features at a decision point (decision_points.disease_features)."""
    return endocrine_resistance(
        ctx.subtype.get("hr", "unknown"), ctx.advanced_disease_day, list(ctx.prior_lines))


def decision_subtype(ctx: DecisionContext) -> dict[str, str]:
    """Subtype keys that hold as of the decision day, added to the receptor
    keys in decision_points.subtype: menopausal status and its basis."""
    age = None if ctx.age_dx_days is None else (ctx.age_dx_days + ctx.as_of_day) / _DAYS_PER_YEAR
    return menopausal_status(ctx.sex, age, ctx.as_of_day, list(ctx.prior_lines))

# Metastatic sites counted as visceral disease. Bone is not visceral.
VISCERAL_SITES = frozenset({"liver", "lung", "brain", "pleura", "peritoneum", "adrenal"})

# An IHC score is a lone digit 0-3, e.g. "Score of 3+", "Score 0".
_IHC_SCORE = re.compile(r"(?<!\d)([0-3])(?!\d)")


# Wording that states a result, lower-cased. Covers the ER/PR, HER2 ISH and
# HER2 summary fields. Everything else (borderline, equivocal, test not done,
# unknown, or wording never seen before) is not a result.
_POSITIVE_WORDING = frozenset({
    "positive",
    "positive/elevated",  # ER, PR
    "positive [amplified]",  # HER2 ISH
    "positive/elevated/amplified",  # HER2 summary
})
_NEGATIVE_WORDING = frozenset({
    "negative",
    "negative/normal",  # ER, PR
    "negative not amplified",  # HER2 ISH
    "negative/normal within normal limits",  # HER2 summary
})


def _status(raw: str | None) -> str | None:
    """Read a receptor field as positive or negative. Anything else is missing."""
    if raw is None:
        return None
    value = raw.strip().lower()
    if value in _POSITIVE_WORDING:
        return "positive"
    if value in _NEGATIVE_WORDING:
        return "negative"
    return None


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


def advanced_disease_day(
    stage_dx: str | None, dmets_at_dx: bool | None, first_dmets_day: int | None
) -> int | None:
    """Day the disease became advanced (distant metastatic), or None if never.

    1. Stage IV with distant metastases at diagnosis: 0, even if first_dmets_day is also set (a later day is a second site, not the anchor).
    2. Stage IV with dmets_at_dx False (locally advanced): not yet advanced; first_dmets_day if present, else None.
    3. Any other stage, or stage missing: first_dmets_day if present, else None.
    4. dmets_at_dx None (unknown): first_dmets_day if present, else None.
    """
    stage_iv = stage_dx is not None and stage_dx.strip().lower() == "stage iv"
    if stage_iv and dmets_at_dx is True:
        return 0
    return first_dmets_day  # rules 2-4 share this branch
