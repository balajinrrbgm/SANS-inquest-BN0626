from inquest.benchmark import run_benchmark


def test_benchmark_reproduces_designed_numbers(case_dir):
    report = run_benchmark(case_dir)
    assert report["ground_truth_count"] == 7

    naive = report["naive"]
    assert naive["true_positives"] == 5
    assert naive["false_positives"] == 2
    assert naive["false_negatives"] == 2
    assert naive["precision"] == 0.7143
    assert naive["recall"] == 0.7143
    assert naive["f1"] == 0.7143
    assert naive["hallucination_rate"] == 0.2857
    assert set(naive["missed_keys"]) == {"FILELESS_INJECTION", "TIMESTOMP"}

    trib = report["tribunal"]
    assert trib["true_positives"] == 7
    assert trib["false_positives"] == 0
    assert trib["false_negatives"] == 0
    assert trib["struck"] == 2
    assert trib["precision"] == 1.0
    assert trib["recall"] == 1.0
    assert trib["f1"] == 1.0
    assert trib["hallucination_rate"] == 0.0


def test_benchmark_improvement_is_positive(case_dir):
    imp = run_benchmark(case_dir)["improvement"]
    assert imp["f1_delta"] > 0
    assert imp["hallucination_reduction"] > 0
