"""Accuracy benchmark: naive single-pass vs the adversarial tribunal.

Runs the same agents over the same evidence with adversarial review off and on,
scores both against documented ground truth, and reports the delta. Fully
reproducible offline (``python -m inquest.benchmark``).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from inquest.tribunal import Tribunal, TribunalResult


@dataclass
class Score:
    label: str
    true_positives: int
    false_positives: int
    false_negatives: int
    struck: int
    precision: float
    recall: float
    f1: float
    hallucination_rate: float
    matched_keys: list[str]
    missed_keys: list[str]
    false_positive_titles: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _gt_keys(finding: dict[str, Any]) -> list[str]:
    return [t[3:] for t in finding.get("tags", []) if t.startswith("gt:")]


def score(label: str, result: TribunalResult, gt_keys: set[str]) -> Score:
    matched: set[str] = set()
    fp_titles: list[str] = []
    tp = fp = 0
    for f in result.findings:
        valid = [k for k in _gt_keys(f) if k in gt_keys]
        if valid:
            tp += 1
            matched.update(valid)
        else:
            fp += 1
            fp_titles.append(f["title"])
    missed = gt_keys - matched
    fn = len(missed)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    active = len(result.findings)
    halluc = fp / active if active else 0.0
    return Score(
        label=label,
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        struck=len(result.struck),
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        hallucination_rate=round(halluc, 4),
        matched_keys=sorted(matched),
        missed_keys=sorted(missed),
        false_positive_titles=fp_titles,
    )


def run_benchmark(case_dir: Path) -> dict[str, Any]:
    case_dir = Path(case_dir)
    gt_path = case_dir.parent / "ground_truth" / f"{case_dir.name}.json"
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    gt_keys = {item["key"] for item in gt["findings"]}

    naive = Tribunal(case_dir).run(adversarial=False)
    tribunal = Tribunal(case_dir).run(adversarial=True)

    naive_score = score("naive single pass (no cross-examination)", naive, gt_keys)
    trib_score = score("adversarial tribunal", tribunal, gt_keys)

    return {
        "case": case_dir.name,
        "ground_truth_count": len(gt_keys),
        "naive": naive_score.to_dict(),
        "tribunal": trib_score.to_dict(),
        "tribunal_iterations": tribunal.iterations,
        "tribunal_messages": len(tribunal.transcript),
        "tribunal_tokens": tribunal.total_tokens,
        "improvement": {
            "f1_delta": round(trib_score.f1 - naive_score.f1, 4),
            "recall_delta": round(trib_score.recall - naive_score.recall, 4),
            "precision_delta": round(trib_score.precision - naive_score.precision, 4),
            "hallucination_reduction": round(
                naive_score.hallucination_rate - trib_score.hallucination_rate, 4
            ),
        },
    }


def format_report(report: dict[str, Any]) -> str:
    lines = [
        f"=== Inquest — Accuracy Benchmark: {report['case']} ===",
        f"Ground-truth findings: {report['ground_truth_count']}",
        "",
    ]
    for key in ("naive", "tribunal"):
        s = report[key]
        lines.append(f"[{s['label']}]")
        lines.append(
            f"  TP={s['true_positives']} FP={s['false_positives']} FN={s['false_negatives']} "
            f"struck={s['struck']}"
        )
        lines.append(
            f"  precision={s['precision']}  recall={s['recall']}  F1={s['f1']}  "
            f"hallucination_rate={s['hallucination_rate']}"
        )
        if s["missed_keys"]:
            lines.append(f"  missed: {', '.join(s['missed_keys'])}")
        if s["false_positive_titles"]:
            lines.append(f"  false positives: {', '.join(s['false_positive_titles'])}")
        lines.append("")
    imp = report["improvement"]
    lines.append(
        f"Adversarial review: F1 +{imp['f1_delta']}, recall +{imp['recall_delta']}, "
        f"precision +{imp['precision_delta']}, hallucination -{imp['hallucination_reduction']} "
        f"over {report['tribunal_iterations']} iteration(s), "
        f"{report['tribunal_messages']} agent messages, {report['tribunal_tokens']} tokens."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):  # pragma: no cover - defensive
                pass

    repo_root = Path(__file__).resolve().parents[2]
    default_case = repo_root / "fixtures" / "case_hrws09"

    p = argparse.ArgumentParser(description="Run the Inquest accuracy benchmark.")
    p.add_argument("--case-dir", default=str(default_case))
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)

    report = run_benchmark(Path(args.case_dir))
    print(json.dumps(report, indent=2) if args.json else format_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
