from inquest.state import Confidence
from inquest.tribunal import Tribunal


def _by_tag(findings, key):
    return [f for f in findings if f"gt:{key}" in f["tags"]]


def test_naive_first_pass_has_false_positives_and_misses(case_dir):
    res = Tribunal(case_dir).run(adversarial=False)
    keys = {t[3:] for f in res.findings for t in f["tags"] if t.startswith("gt:")}
    # naive pass never reaches the depth analyst and drops the fileless hypothesis
    assert "TIMESTOMP" not in keys
    assert "FILELESS_INJECTION" not in keys
    # the two credulous over-claims survive (no skeptic)
    titles = {f["title"] for f in res.findings}
    assert any("svchost.exe" in t for t in titles)
    assert any("exfiltration" in t.lower() for t in titles)
    assert res.struck == []


def test_adversarial_tribunal_is_clean(case_dir):
    res = Tribunal(case_dir).run(adversarial=True)
    keys = {t[3:] for f in res.findings for t in f["tags"] if t.startswith("gt:")}
    assert keys == {
        "IA_PHISHING_MACRO", "BEACON_DROP", "C2_BEACON", "FILELESS_INJECTION",
        "PERSISTENCE_SCHEDULED_TASK", "CREDENTIAL_THEFT", "TIMESTOMP",
    }
    # no false positives survive
    assert all(any(t.startswith("gt:") for t in f["tags"]) for f in res.findings)
    assert len(res.struck) == 2


def test_skeptic_strikes_known_good_and_unsupported(case_dir):
    res = Tribunal(case_dir).run(adversarial=True)
    struck_titles = {f["title"] for f in res.struck}
    assert any("svchost.exe" in t for t in struck_titles)
    assert any("exfiltration" in t.lower() for t in struck_titles)


def test_fileless_hypothesis_elevated_by_correlator(case_dir):
    res = Tribunal(case_dir).run(adversarial=True)
    fileless = _by_tag(res.findings, "FILELESS_INJECTION")
    assert len(fileless) == 1
    assert fileless[0]["confidence"] in (Confidence.INFERRED.value, Confidence.CONFIRMED.value)


def test_timestomp_only_found_on_remand(case_dir):
    res = Tribunal(case_dir).run(adversarial=True)
    assert _by_tag(res.findings, "TIMESTOMP")
    assert res.iterations >= 1  # at least one self-correction iteration ran
    # the deepen node appears in the executed graph path
    assert "deepen" in res.graph_path


def test_beacon_drop_corroborated_to_confirmed(case_dir):
    res = Tribunal(case_dir).run(adversarial=True)
    drop = _by_tag(res.findings, "BEACON_DROP")[0]
    assert drop["confidence"] == Confidence.CONFIRMED.value
    assert len(drop["sources"]) >= 2


def test_run_reaches_fixed_point_without_runaway(case_dir):
    # high iteration budget must still terminate (no infinite remand loop)
    res = Tribunal(case_dir).run(adversarial=True, max_iterations=10)
    assert res.graph_path[-1] == "report"
    assert len(_by_tag(res.findings, "TIMESTOMP")) == 1  # timestomp not re-created


def test_transcript_is_recorded(case_dir):
    res = Tribunal(case_dir).run(adversarial=True)
    assert len(res.transcript) > 10
    assert all({"seq", "sender", "recipient", "kind"} <= set(m) for m in res.transcript)
