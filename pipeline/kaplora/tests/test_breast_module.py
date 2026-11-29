import pytest
from kaplora import diseases
from kaplora.diseases.breast import advanced_disease_day, VISCERAL_SITES


def test_registry_returns_breast_module():
    mod = diseases.get("breast")
    assert hasattr(mod, "derive_subtype")
    assert hasattr(mod, "advanced_disease_day")


def test_registry_rejects_unknown_disease():
    with pytest.raises(ValueError):
        diseases.get("unicorn")


def test_de_novo_stage_iv_is_day_zero():
    assert advanced_disease_day("Stage IV", True, None) == 0


def test_stage_iv_with_later_mets_day_still_zero():
    # mets present at dx: the later day is a second site, not the anchor
    assert advanced_disease_day("Stage IV", True, 300) == 0


def test_early_stage_relapse_uses_first_mets_day():
    assert advanced_disease_day("Stage II", False, 400) == 400


def test_stage_iv_without_distant_mets_uses_first_mets_day():
    # GENIE allows "stage IV with no distant metastases" (locally advanced)
    assert advanced_disease_day("Stage IV", False, 250) == 250


def test_never_metastatic_is_none():
    assert advanced_disease_day("Stage I", False, None) is None


def test_unknown_mets_status_falls_back_to_mets_day():
    assert advanced_disease_day("Stage IV", None, 100) == 100
    assert advanced_disease_day("Stage IV", None, None) is None


def test_visceral_sites_is_a_set_of_lowercase_strings():
    assert isinstance(VISCERAL_SITES, frozenset)
    assert all(s == s.lower() for s in VISCERAL_SITES)
    assert "liver" in VISCERAL_SITES and "bone" not in VISCERAL_SITES