"""Tests for kaplora.rules.alterations: which sequencing calls become
alterations on a genomic event (rule alt-v1).

Mutations are kept when they change the protein; copy number only at the
high-confidence calls (±2). Inputs use the MAF and GISTIC source vocabulary.
"""

import pytest

from kaplora.genie import values as v
from kaplora.rules.alterations import (
    ALTERATION_RULE_VERSION,
    MUTATION_CLASSES_KEPT,
    copy_number_kind,
    mutation_kept,
)


def test_version():
    assert ALTERATION_RULE_VERSION == "alt-v1"


@pytest.mark.parametrize("variant_class", [
    "Missense_Mutation",  # PIK3CA H1047R, ESR1 D538G: the hotspots that matter are missense
    "Nonsense_Mutation",  # truncates the protein: loss of a suppressor such as PTEN
    "Frame_Shift_Del", "Frame_Shift_Ins",  # shifts the reading frame: loss of function
    "In_Frame_Del", "In_Frame_Ins",  # adds or removes amino acids; can activate (e.g. ERBB2 exon 20)
    "Splice_Site",  # breaks the joining of exons: usually loss of function
    "Translation_Start_Site", "Nonstop_Mutation",  # lose the start or the stop codon
])
def test_protein_changing_mutation_is_kept(variant_class: str):
    assert mutation_kept(variant_class)


@pytest.mark.parametrize("variant_class", [
    "Silent",  # DNA changes, protein does not
    "Splice_Region",  # near, not at, the splice site: effect usually unknown (VERIFY)
    "3'UTR", "5'UTR", "3'Flank", "5'Flank", "Intron", "IGR",  # outside the coding sequence
    "RNA", "lincRNA", "Targeted_Region",
])
def test_non_coding_or_silent_mutation_is_dropped(variant_class: str):
    assert not mutation_kept(variant_class)


def test_wording_outside_the_maf_vocabulary_is_dropped():
    # Unknown wording cannot be judged protein-changing; the ETL counts it in QA.
    assert not mutation_kept("Missense")


def test_kept_classes_are_documented_source_wording():
    assert MUTATION_CLASSES_KEPT <= v.VARIANT_CLASSES


@pytest.mark.parametrize("call, kind", [
    (2.0, "amplification"),  # high-level gain: e.g. ERBB2, CCND1, FGFR1
    (-2.0, "deletion"),  # both copies lost: e.g. PTEN, RB1
    (1.0, None),  # single-copy gain: unreliable on panels
    (-1.0, None),  # shallow loss: unreliable on panels
    (-1.5, None),  # some panels' intermediate loss call: not deep
    (0.0, None),
])
def test_copy_number_kind(call: float, kind: str | None):
    assert copy_number_kind(call) == kind


@pytest.mark.parametrize("call", [float("nan"), float("inf")])
def test_copy_number_not_a_call_raises(call: float):
    with pytest.raises(ValueError):
        copy_number_kind(call)
