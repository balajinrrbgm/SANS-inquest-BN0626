import pytest

from inquest.audit import AuditLog
from inquest.evidence import EvidenceHarness, ToolNotAllowed


def test_unknown_tool_rejected(case_dir):
    h = EvidenceHarness(case_dir, AuditLog())
    with pytest.raises(ToolNotAllowed):
        h.read("rm_rf")


def test_read_logs_exec_and_parses(case_dir):
    audit = AuditLog()
    h = EvidenceHarness(case_dir, audit)
    reading = h.read("amcache")
    assert reading.exec_id == "EX-0001"
    assert len(reading.records) == 5
    assert audit.has_exec("EX-0001")
    rec = audit.get_exec("EX-0001")
    assert rec.record_count == 5
    assert rec.stdout_sha256  # output hashed for chain of custody


def test_read_is_cached(case_dir):
    audit = AuditLog()
    h = EvidenceHarness(case_dir, audit)
    first = h.read("mft")
    second = h.read("mft")
    assert first is second
    assert audit.exec_ids == ["EX-0001"]  # only one execution recorded


def test_missing_fixture_returns_empty(tmp_path):
    audit = AuditLog()
    h = EvidenceHarness(tmp_path, audit)
    reading = h.read("mft")
    assert reading.records == []
