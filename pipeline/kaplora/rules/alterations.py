"""Which sequencing calls become alterations on a genomic event. Pure: no I/O.

Any logic change here bumps ALTERATION_RULE_VERSION and needs a new
dataset load. Mirrored in docs/rules/alterations.md.

1. A mutation is kept when its MAF Variant_Classification changes the
   protein: missense, nonsense, frameshift and in-frame insertions or
   deletions, splice site, start-codon loss, stop-codon loss.
2. Silent, splice-region, untranslated, intronic, flanking, intergenic and
   non-coding RNA calls are dropped. So is any wording outside the MAF
   vocabulary: it cannot be judged (the ETL counts it in QA).
3. A copy-number call of 2 or more is an amplification; -2 or less is a
   deletion (both copies lost). Shallow calls (-1.5, -1, 1) and 0 give no
   alteration: panels call them unreliably.
4. A copy-number call that is not a finite number is malformed and raises.

Which kept alterations matter clinically (oncogenic, actionable) is not
decided here; that is a later rule over the stored list.
"""

from math import isfinite

ALTERATION_RULE_VERSION = "alt-v1"

MUTATION_CLASSES_KEPT: frozenset[str] = frozenset({
    "Missense_Mutation", "Nonsense_Mutation",
    "Frame_Shift_Del", "Frame_Shift_Ins", "In_Frame_Del", "In_Frame_Ins",
    "Splice_Site", "Translation_Start_Site", "Nonstop_Mutation",
})  # Splice_Region left out: VERIFY

AMPLIFICATION_AT = 2.0  # VERIFY
DELETION_AT = -2.0  # VERIFY

AMPLIFICATION, DELETION = "amplification", "deletion"


def mutation_kept(variant_class: str) -> bool:
    """True if a mutation of this MAF class changes the protein."""
    return variant_class in MUTATION_CLASSES_KEPT


def copy_number_kind(call: float) -> str | None:
    """'amplification', 'deletion', or None for a call that is not kept."""
    if not isfinite(call):
        raise ValueError(f"copy-number call {call!r} is not a number")
    if call >= AMPLIFICATION_AT:
        return AMPLIFICATION
    if call <= DELETION_AT:
        return DELETION
    return None
