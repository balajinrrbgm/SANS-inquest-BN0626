from inquest.state import (
    CaseState,
    Claim,
    Confidence,
    EvidenceRef,
    Family,
    Objection,
    ObjectionKind,
)


def test_claim_id_sequence_is_zero_padded():
    s = CaseState(case_id="c")
    assert s.next_claim_id() == "C-001"
    assert s.next_claim_id() == "C-002"


def test_active_excludes_struck_and_hypothesis():
    s = CaseState(case_id="c")
    s.add_claim(Claim(claim_id="C-001", author="a", title="h", description="",
                      confidence=Confidence.HYPOTHESIS))
    s.add_claim(Claim(claim_id="C-002", author="a", title="i", description="",
                      confidence=Confidence.INFERRED))
    s.add_claim(Claim(claim_id="C-003", author="a", title="s", description="",
                      confidence=Confidence.STRUCK))
    s.add_claim(Claim(claim_id="C-004", author="a", title="c", description="",
                      confidence=Confidence.CONFIRMED))
    active_ids = {c.claim_id for c in s.active()}
    assert active_ids == {"C-002", "C-004"}
    assert len(s.all()) == 4


def test_find_by_tag():
    s = CaseState(case_id="c")
    s.add_claim(Claim(claim_id="C-001", author="a", title="t", description="",
                      tags=["gt:TIMESTOMP"]))
    assert s.find_by_tag("gt:TIMESTOMP").claim_id == "C-001"
    assert s.find_by_tag("gt:NOPE") is None


def test_claim_to_dict_roundtrips_enums():
    c = Claim(claim_id="C-001", author="a", title="t", description="d",
              evidence_refs=[EvidenceRef("EX-0001", "mft", "x")],
              confidence=Confidence.CONFIRMED,
              objections=[Objection(by="Skeptic", kind=ObjectionKind.SINGLE_SOURCE, reason="r")],
              sources=[Family.DISK.value])
    d = c.to_dict()
    assert d["confidence"] == "CONFIRMED"
    assert d["objections"][0]["kind"] == "SINGLE_SOURCE"
    assert d["evidence_refs"][0]["exec_id"] == "EX-0001"
