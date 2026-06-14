"""Shared case state, claims, objections and the agent-to-agent message model.

Everything the tribunal produces is a mutation of :class:`CaseState`. Agents do
not talk to each other directly — they post :class:`Message` objects to the
:class:`~inquest.bus.MessageBus` and read/modify the shared claim ledger. This
keeps every interaction observable and replayable (judging criterion #5).
"""

from __future__ import annotations

import enum
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class Family(str, enum.Enum):
    """Independent evidence source families. Corroboration counts families."""

    DISK = "disk"
    LOG = "log"
    MEMORY = "memory"


class Confidence(str, enum.Enum):
    """A claim's standing after (any) adversarial review.

    * ``HYPOTHESIS`` — a lead a single investigator raised; not yet reportable.
    * ``INFERRED``   — supported by one source family and survived challenge.
    * ``CONFIRMED``  — corroborated across >= 2 independent families.
    * ``DISPUTED``   — survived a strike attempt but remains contested; reported
      with the dispute attached rather than silently kept or dropped.
    * ``STRUCK``     — the Skeptic's objection was upheld; removed from findings
      but preserved (with the reason) for the audit trail.
    """

    HYPOTHESIS = "HYPOTHESIS"
    INFERRED = "INFERRED"
    CONFIRMED = "CONFIRMED"
    DISPUTED = "DISPUTED"
    STRUCK = "STRUCK"


class ObjectionKind(str, enum.Enum):
    UNGROUNDED = "UNGROUNDED"          # cites no real tool execution
    UNSUPPORTED = "UNSUPPORTED"        # cites evidence that does not support the claim
    SINGLE_SOURCE = "SINGLE_SOURCE"    # asserted as fact on one source only
    KNOWN_GOOD = "KNOWN_GOOD"          # subject matches a known-good baseline
    NEEDS_DEPTH = "NEEDS_DEPTH"        # plausible but requires deeper analysis


@dataclass
class EvidenceRef:
    """A pointer from a claim to the exact tool execution that supports it."""

    exec_id: str
    artifact: str
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Objection:
    """A Skeptic's challenge to a claim."""

    by: str
    kind: ObjectionKind
    reason: str
    ts: str = field(default_factory=utcnow_iso)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = self.kind.value
        return d


@dataclass
class Claim:
    """A candidate forensic finding moving through the tribunal."""

    claim_id: str
    author: str
    title: str
    description: str
    evidence_refs: list[EvidenceRef] = field(default_factory=list)
    mitre: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    confidence: Confidence = Confidence.HYPOTHESIS
    objections: list[Objection] = field(default_factory=list)
    rulings: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)
    created: str = field(default_factory=utcnow_iso)
    updated: str = field(default_factory=utcnow_iso)

    def touch(self) -> None:
        self.updated = utcnow_iso()

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "author": self.author,
            "title": self.title,
            "description": self.description,
            "evidence_refs": [r.to_dict() for r in self.evidence_refs],
            "mitre": self.mitre,
            "sources": self.sources,
            "confidence": self.confidence.value,
            "objections": [o.to_dict() for o in self.objections],
            "rulings": self.rulings,
            "tags": self.tags,
            "meta": self.meta,
            "created": self.created,
            "updated": self.updated,
        }


@dataclass
class Message:
    """One agent-to-agent communication, logged with timestamp + token usage."""

    seq: int
    ts: str
    sender: str
    recipient: str
    kind: str
    subject: str
    summary: str
    refs: list[str] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Directive:
    """An Adjudicator instruction issued on remand (drives the next iteration)."""

    action: str               # e.g. "examine_timestamps"
    subject: str              # e.g. r"C:\ProgramData\svch0st.exe"
    rationale: str


@dataclass
class CaseState:
    """The single shared object every agent reads and mutates."""

    case_id: str
    max_iterations: int = 3
    iteration: int = 0
    adversarial: bool = True
    # parsed tool output keyed by a logical name (e.g. "mft", "pslist")
    evidence: dict[str, Any] = field(default_factory=dict)
    claims: dict[str, Claim] = field(default_factory=dict)
    directives: list[Directive] = field(default_factory=list)
    _counter: int = 0

    # -- claim ledger helpers ------------------------------------------------
    def next_claim_id(self) -> str:
        self._counter += 1
        return f"C-{self._counter:03d}"

    def add_claim(self, claim: Claim) -> Claim:
        self.claims[claim.claim_id] = claim
        return claim

    def find_by_tag(self, tag: str) -> Claim | None:
        for c in self.claims.values():
            if tag in c.tags:
                return c
        return None

    def active(self) -> list[Claim]:
        """Reportable claims: survived review and rose above HYPOTHESIS."""
        return [
            c for c in self.claims.values()
            if c.confidence not in (Confidence.STRUCK, Confidence.HYPOTHESIS)
        ]

    def all(self) -> list[Claim]:
        return list(self.claims.values())
