"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CASE = REPO_ROOT / "fixtures" / "case_hrws09"


@pytest.fixture
def case_dir() -> Path:
    """Path to the bundled synthetic case (read-only, safe to share)."""
    return CASE


@pytest.fixture
def ground_truth_keys() -> set[str]:
    import json

    gt = json.loads((REPO_ROOT / "fixtures" / "ground_truth" / "case_hrws09.json").read_text())
    return {item["key"] for item in gt["findings"]}
