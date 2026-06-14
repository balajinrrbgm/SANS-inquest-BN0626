"""Inquest — adversarial multi-agent DFIR tribunal for Protocol SIFT.

Specialized investigator agents (disk / memory / log) propose findings from
read-only evidence; a Correlator reconciles them across sources; a Skeptic
cross-examines every claim and moves to strike the unsupported ones; an
Adjudicator rules and can remand for deeper analysis. The result is a set of
confidence-rated, evidence-cited findings with a full agent-to-agent transcript.
"""

from inquest.state import (
    CaseState,
    Claim,
    Confidence,
    EvidenceRef,
    Family,
    Objection,
    ObjectionKind,
)
from inquest.tribunal import Tribunal, TribunalResult

__version__ = "0.1.0"

__all__ = [
    "Tribunal",
    "TribunalResult",
    "CaseState",
    "Claim",
    "Confidence",
    "EvidenceRef",
    "Family",
    "Objection",
    "ObjectionKind",
    "__version__",
]
