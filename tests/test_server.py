from inquest.server import _result_payload


def test_result_payload_shape(case_dir):
    payload = _result_payload(case_dir, adversarial=True, max_iterations=3)
    assert payload["mode"] == "adversarial"
    assert payload["case"] == "case_hrws09"
    assert len(payload["findings"]) == 7
    assert len(payload["struck"]) == 2
    assert payload["transcript"]
    assert payload["graph_path"][-1] == "report"


def test_result_payload_naive(case_dir):
    payload = _result_payload(case_dir, adversarial=False, max_iterations=3)
    assert payload["mode"] == "naive"
    assert payload["struck"] == []
