"""Evidence harness: runs read-only forensic tools and returns typed records.

This is the *only* way agents touch evidence. It mirrors the Veritas safety
posture — there is no generic shell, only allow-listed read-only tool keys — but
its job in the multi-agent design is narrower: acquire evidence once, parse it,
assign a stable ``exec_id``, and hand compact records to the investigator agents.

In simulation mode (default) it reads pre-captured tool output from
``<case>/sim/<fixture>`` so the whole tribunal is reproducible offline with no
third-party dependencies. In live mode it would shell out to the real SIFT tool
with ``shell=False`` (left as a thin, clearly marked hook).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from inquest.audit import AuditLog
from inquest.parsers import PARSERS, TOOL_SPECS


class ToolNotAllowed(Exception):
    """Raised when a tool key is not on the read-only allow-list."""


class ToolReading:
    """Parsed output of one tool execution, linked to its audit record."""

    def __init__(self, exec_id: str, tool_key: str, records: list[dict[str, Any]]):
        self.exec_id = exec_id
        self.tool_key = tool_key
        self.records = records

    def __len__(self) -> int:
        return len(self.records)


class EvidenceHarness:
    """Acquires and parses evidence; logs every read to the audit trail."""

    def __init__(self, case_dir: Path, audit: AuditLog, mode: str = "simulation"):
        self.case_dir = Path(case_dir)
        self.audit = audit
        self.mode = mode
        self._cache: dict[str, ToolReading] = {}

    def read(self, tool_key: str) -> ToolReading:
        if tool_key not in TOOL_SPECS:
            raise ToolNotAllowed(
                f"{tool_key!r} is not an allow-listed read-only tool. "
                f"Allowed: {sorted(TOOL_SPECS)}"
            )
        if tool_key in self._cache:
            return self._cache[tool_key]

        _name, binary, fixture = TOOL_SPECS[tool_key]
        started = time.perf_counter()
        stdout = self._acquire(fixture)
        records = PARSERS[tool_key](stdout)
        duration_ms = int((time.perf_counter() - started) * 1000)

        rec = self.audit.record_exec(
            tool_key=tool_key,
            binary=binary,
            argv=[binary],
            mode=self.mode,
            stdout=stdout,
            record_count=len(records),
            duration_ms=duration_ms,
            note=f"read-only acquisition of {tool_key}",
        )
        reading = ToolReading(rec.exec_id, tool_key, records)
        self._cache[tool_key] = reading
        return reading

    def _acquire(self, fixture: str) -> str:
        if self.mode == "simulation":
            fpath = self.case_dir / "sim" / fixture
            if not fpath.exists():
                return ""
            # plain read-only open; evidence is never opened writable
            return fpath.read_text(encoding="utf-8", errors="replace")
        raise NotImplementedError(  # pragma: no cover - live mode runs on SIFT
            "live mode would invoke the real SIFT binary with shell=False"
        )
