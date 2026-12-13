"""Hand-written synthetic patients, one per situation the ETL must handle.

Made-up people. Nothing here comes from a real record. Each case names in
`why` the one thing it exercises; keep cases minimal so a failure points at
that thing.
"""

from kaplora.genie import values as v
from kaplora.genie.synthetic_truth import (
    Assessment, Drug, Fusion, Marker, Met, Mutation, Regimen, Sample, TruthPatient,
)

_D = v.DRUG_SOURCE_NAMES
_PROG, _STABLE = v.STATUS_PROGRESSING, v.STATUS_STABLE


def _reg(number: int, start: int, end: int | None, *drug_ids: str) -> Regimen:
    """A regimen whose drugs all share one start and one end."""
    return Regimen(number, tuple(Drug(_D.get(d, d), start, end) for d in drug_ids))


def _patient(record_id: str, why: str, **changes: object) -> TruthPatient:
    """The default patient: HR+/HER2-low (IHC 1+), stage II, alive at day 1500."""
    fields: dict[str, object] = dict(
        dx_day_from_birth=16000, stage=v.STAGE_II,
        er=v.RECEPTOR_POSITIVE, pr=v.RECEPTOR_POSITIVE,
        her2_ihc=v.IHC_1, her2_ish=v.ISH_NOT_DOCUMENTED,
        her2_summary=v.HER2_SUMMARY_NEGATIVE, last_alive_day=1500,
    )
    return TruthPatient(record_id, why, **{**fields, **changes})


def _markers(marker: str, unit: str, *day_values: tuple[int, float]) -> tuple[Marker, ...]:
    return tuple(Marker(day, marker, value, unit) for day, value in day_values)


_CA15_3 = (v.MARKER_CA15_3, v.UNIT_U_PER_ML)
_CEA = (v.MARKER_CEA, v.UNIT_NG_PER_ML)

_MISSENSE, _NONSENSE = v.VARIANT_MISSENSE, v.VARIANT_NONSENSE

_DE_NOVO = dict(stage=v.STAGE_IV, mets=(Met("bone", 0),))
_LET_PALBO = ("letrozole", "palbociclib")

CASES: tuple[TruthPatient, ...] = (
    _patient(
        "SYN-G01", "relapse on adjuvant endocrine therapy, then two metastatic lines",
        mets=(Met("bone", 700),),
        regimens=(_reg(1, 30, 700, "anastrozole"), _reg(2, 720, 1100, *_LET_PALBO),
                  _reg(3, 1110, 1400, "fulvestrant")),
        scans=(Assessment(900, _STABLE), Assessment(1090, _PROG), Assessment(1380, _PROG)),
        # CA15-3 doubling over the 60 days before each line start (720, 1110); CEA flat.
        markers=_markers(*_CA15_3, (660, 30.0), (690, 42.0), (720, 60.0),
                         (1050, 80.0), (1110, 160.0))
        + _markers(*_CEA, (660, 3.0), (720, 3.0)),
        expect_hr="positive", expect_her2="low", expect_metastatic_lines=2,
    ),
    _patient(
        "SYN-G02", "HER2-low via IHC 2+ with ISH not amplified; de novo; still on line 1",
        her2_ihc=v.IHC_2, her2_ish=v.ISH_NEGATIVE,
        stage=v.STAGE_IV, mets=(Met("bone", 0), Met("liver", 0)),
        regimens=(_reg(1, 20, None, *_LET_PALBO),), scans=(Assessment(200, _STABLE),),
        markers=_markers(*_CA15_3, (10, 55.0)),  # one result: no slope
        samples=(Sample(
            specimen_day=0, why="copy number: only ±2 kept; mutation kept",
            mutations=(Mutation("PIK3CA", _MISSENSE, "p.E545K"),),
            # FGFR1 high-level gain and RB1 two-copy loss are kept; a one-copy
            # CCND1 gain and NF1's intermediate -1.5 are not.
            copy_number=(("FGFR1", "2"), ("CCND1", "1"), ("RB1", "-2"), ("NF1", "-1.5")),
            expect_alterations=("PIK3CA mutation", "FGFR1 amplification", "RB1 deletion"),
        ),),
        expect_her2="low", expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G03", "HER2 unknown: IHC 2+ with no ISH and no summary call",
        her2_ihc=v.IHC_2, her2_summary=v.HER2_SUMMARY_UNKNOWN,
        stage=v.STAGE_III, regimens=(_reg(1, 40, 900, "anastrozole"),),
        samples=(Sample(
            why="fusion listed under both partners; splice-region call dropped; one gene off the panel",
            mutations=(Mutation("PTEN", _NONSENSE, "p.R130*"),
                       Mutation("PTEN", "Splice_Region", ""),  # near, not at, the splice site
                       # Not on SYNPANEL: kept, and flagged by the off-panel QA check.
                       Mutation("KMT2C", _NONSENSE, "p.R4549*")),
            fusions=(Fusion("ESR1", "ESR1-CCDC170 fusion"), Fusion("CCDC170", "ESR1-CCDC170 fusion")),
            expect_alterations=("PTEN mutation", "KMT2C mutation", "ESR1 fusion", "CCDC170 fusion"),
        ),),
        expect_her2="unknown", expect_metastatic_lines=0,
    ),
    _patient(
        "SYN-G04", "HER2 zero: IHC 0; also no panel-test report",
        her2_ihc=v.IHC_0, samples=(), expect_her2="zero",
    ),
    _patient(
        "SYN-G05", "HER2 positive: ISH amplified overrides IHC 1+",
        her2_ish=v.ISH_POSITIVE, her2_summary=v.HER2_SUMMARY_POSITIVE,
        # A local recurrence is neither the untreated primary nor a distant metastasis.
        samples=(Sample(sample_type=v.SAMPLE_LOCAL_RECURRENCE,
                        why="local recurrence: specimen unknown; sequenced, nothing found"),),
        expect_her2="positive",
    ),
    _patient(
        "SYN-G06", "HR negative: ER and PR both negative",
        er=v.RECEPTOR_NEGATIVE, pr=v.RECEPTOR_NEGATIVE, her2_ihc=v.IHC_0, **_DE_NOVO,
        # Capecitabine paused 120 days with no progression, then restarted: the
        # source curates two regimens (a break of 8+ weeks); we keep one line.
        regimens=(_reg(1, 15, 300, "capecitabine"), _reg(2, 420, 600, "capecitabine")),
        expect_hr="negative", expect_her2="zero", expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G07", "redacted trial drug: named Investigational Drug, end equals start",
        **_DE_NOVO,
        regimens=(_reg(1, 20, 400, "letrozole"), _reg(2, 420, 420, "investigational_redacted")),
        scans=(Assessment(410, _PROG),), expect_metastatic_lines=2,
        samples=(Sample(), Sample(
            report_day=None, specimen_day=380, sample_type=v.SAMPLE_METASTATIC,
            mutations=(Mutation("ESR1", _MISSENSE, "p.Y537S"),),
            why="report day blank: when the result was known is unknown, so no event",
        )),
    ),
    _patient(
        "SYN-G08", "drug name not in the ontology: becomes unresolved:<slug>",
        **_DE_NOVO, regimens=(_reg(1, 20, 500, v.DRUG_NOT_IN_ONTOLOGY),),
        expect_metastatic_lines=1,
        samples=(Sample(), Sample(
            in_panel_file=False, mutations=(Mutation("AKT1", _MISSENSE, "p.E17K"),),
            why="sample in the genomic files with no panel-test row: not placed, counted",
        )),
    ),
    _patient(
        "SYN-G09", "ovarian suppression: goserelin, under the guide's misspelt name",
        **_DE_NOVO, regimens=(_reg(1, 20, 600, "goserelin", "exemestane"),),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G10", "oncologist calls progression (day 300) before imaging does (day 400)",
        **_DE_NOVO, regimens=(_reg(1, 20, 420, *_LET_PALBO),),
        scans=(Assessment(300, _STABLE), Assessment(400, _PROG)),
        visits=(Assessment(300, _PROG),),
        markers=_markers(*_CEA, (5, 8.0), (20, 6.0)),  # CEA only, falling
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G11", "undefined outcome: last known alive on the day line 1 starts",
        **_DE_NOVO, regimens=(_reg(1, 200, None, "letrozole"),), last_alive_day=200,
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G12", "source error: a regimen starts after the recorded death day",
        **_DE_NOVO, regimens=(_reg(1, 500, 520, "capecitabine"),),
        death_day=480, last_alive_day=480,
    ),
    _patient(
        "SYN-G13", "two index breast cancers: skipped",
        index_cancer_count=2, expect_skip="multiple_index_cancers",
    ),
    _patient(
        "SYN-G14", "diagnosis day missing: skipped",
        dx_day_from_birth=None, expect_skip="missing_diagnosis_day",
    ),
    _patient(
        "SYN-G15", "switch without progression: two regimens are one line",
        **_DE_NOVO,
        regimens=(_reg(1, 20, 200, *_LET_PALBO), _reg(2, 210, 800, "letrozole", "everolimus")),
        scans=(Assessment(150, _STABLE), Assessment(500, _STABLE)),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G16", "death on treatment with no recorded progression",
        **_DE_NOVO, regimens=(_reg(1, 20, None, "fulvestrant"),),
        scans=(Assessment(150, _STABLE),), death_day=260, last_alive_day=260,
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G18", "postmenopausal by age: 62 at diagnosis",
        dx_day_from_birth=22650, **_DE_NOVO, regimens=(_reg(1, 20, None, "letrozole"),),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G19", "premenopausal: adjuvant goserelin + exemestane ended at relapse",
        mets=(Met("bone", 600),),
        regimens=(_reg(1, 30, 600, "goserelin", "exemestane"), _reg(2, 620, None, "fulvestrant")),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G20", "premenopausal by age: 35 at diagnosis, no prior chemotherapy",
        dx_day_from_birth=12800, **_DE_NOVO, regimens=(_reg(1, 20, None, *_LET_PALBO),),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G21", "postmenopausal: five years of adjuvant letrozole alone, late relapse",
        mets=(Met("bone", 2600),), last_alive_day=3000,
        regimens=(_reg(1, 30, 1900, "letrozole"), _reg(2, 2620, None, "fulvestrant")),
        expect_metastatic_lines=1,
        # ESR1 mutations are acquired under aromatase inhibitors: absent from
        # the primary, found in the metastasis biopsied at relapse.
        samples=(Sample(why="primary: sequenced, nothing found"), Sample(
            specimen_day=2600, report_day=2615, sample_type=v.SAMPLE_METASTATIC,
            mutations=(Mutation("ESR1", _MISSENSE, "p.D538G"), Mutation("PIK3CA", _MISSENSE, "p.H1047R"),
                       Mutation("TP53", v.VARIANT_SILENT, "p.P72P")),  # silent: protein unchanged
            why="metastatic sample, event on the report day; silent call dropped",
            expect_alterations=("ESR1 mutation", "PIK3CA mutation"),
        )),
    ),
    _patient(
        "SYN-G22", "metastatic site recorded without a day: dropped, with an issue",
        # Liver is visceral, so dropping it undercounts visceral disease.
        mets=(Met("bone", 700), Met("liver", None)),
        regimens=(_reg(1, 720, None, "letrozole"),),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G23", "drug with no start day: dropped from the line, with an issue",
        **_DE_NOVO,
        regimens=(Regimen(1, (Drug(_D["letrozole"], 20, None), Drug(_D["palbociclib"], None, None))),),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G24", "relapse 170 days after completing five years of adjuvant letrozole",
        mets=(Met("bone", 2000),), last_alive_day=2500,
        regimens=(_reg(1, 30, 1830, "letrozole"), _reg(2, 2020, None, "fulvestrant")),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G25", "adjuvant tamoxifen then anastrozole, relapse on anastrozole after 2 years",
        # One adjuvant course for timing (from day 30); classes name only the drug at relapse.
        mets=(Met("bone", 1200),),
        regimens=(_reg(1, 30, 760, "tamoxifen"), _reg(2, 770, 1200, "anastrozole"),
                  _reg(3, 1220, None, "fulvestrant")),
        expect_metastatic_lines=1,
    ),
    _patient(
        "SYN-G17", "undocumented wording: ER text not in the synopsis, counted in QA",
        er="Positive (weak)", pr=v.RECEPTOR_NEGATIVE,
        expect_hr="unknown",  # one unreadable, one negative: cannot call it
    ),
)
