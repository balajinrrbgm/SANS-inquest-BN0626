"""The Tribunal — assembles the agent graph and runs a case to a verdict.

Graph (adversarial mode):

    dispatch → investigate_disk → investigate_memory → investigate_log
        → correlate → prosecute → adjudicate
              ├─ remand → deepen → correlate (loop)
              └─ done   → report → END

In non-adversarial ("naive") mode the same investigators run, but the
correlate / prosecute / adjudicate / deepen stages are skipped — the raw first
pass goes straight to the report. That single switch isolates exactly what the
adversarial multi-agent review contributes (see ``docs/ACCURACY_REPORT.md``).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from inquest.agents import (
    Adjudicator,
    Correlator,
    DepthAnalyst,
    Dispatcher,
    DiskInvestigator,
    LogInvestigator,
    MemoryInvestigator,
    Reporter,
    Skeptic,
)
from inquest.audit import AuditLog
from inquest.bus import MessageBus
from inquest.evidence import EvidenceHarness
from inquest.graph import END, StateGraph
from inquest.llm import Reasoner
from inquest.state import CaseState, Confidence


@dataclass
class TribunalResult:
    case_id: str
    adversarial: bool
    iterations: int
    findings: list[dict[str, Any]]
    struck: list[dict[str, Any]]
    transcript: list[dict[str, Any]]
    tool_runs: int
    total_tokens: int
    graph_path: list[str]


class Tribunal:
    def __init__(
        self,
        case_dir: Path,
        *,
        mode: str = "simulation",
        audit_path: Path | None = None,
        bus_path: Path | None = None,
        reasoner: Reasoner | None = None,
    ):
        self.case_dir = Path(case_dir)
        self.audit = AuditLog(audit_path)
        self.bus = MessageBus(bus_path)
        self.harness = EvidenceHarness(self.case_dir, self.audit, mode=mode)
        self.reasoner = reasoner
        # instantiate the agent ensemble
        self.dispatcher = Dispatcher(self.bus, reasoner)
        self.disk = DiskInvestigator(self.bus, reasoner)
        self.memory = MemoryInvestigator(self.bus, reasoner)
        self.log = LogInvestigator(self.bus, reasoner)
        self.correlator = Correlator(self.bus, reasoner)
        self.skeptic = Skeptic(self.bus, reasoner)
        self.adjudicator = Adjudicator(self.bus, reasoner)
        self.depth = DepthAnalyst(self.bus, reasoner)
        self.reporter = Reporter(self.bus, reasoner)

    # -- graph node functions ------------------------------------------------
    def _dispatch(self, s: CaseState) -> CaseState:
        self.dispatcher.run(s, self.harness)
        return s

    def _disk(self, s: CaseState) -> CaseState:
        self.disk.run(s, self.harness)
        return s

    def _memory(self, s: CaseState) -> CaseState:
        self.memory.run(s, self.harness)
        return s

    def _log(self, s: CaseState) -> CaseState:
        self.log.run(s, self.harness)
        return s

    def _correlate(self, s: CaseState) -> CaseState:
        self.correlator.run(s, self.harness)
        return s

    def _prosecute(self, s: CaseState) -> CaseState:
        self.skeptic.run(s, self.harness)
        return s

    def _adjudicate(self, s: CaseState) -> CaseState:
        s._decision = self.adjudicator.rule(s, self.harness)  # type: ignore[attr-defined]
        return s

    def _deepen(self, s: CaseState) -> CaseState:
        self.depth.run(s, self.harness)
        return s

    def _report(self, s: CaseState) -> CaseState:
        self.reporter.run(s, self.harness)
        return s

    def _build_graph(self):
        g: StateGraph[CaseState] = StateGraph()
        g.add_node("dispatch", self._dispatch)
        g.add_node("investigate_disk", self._disk)
        g.add_node("investigate_memory", self._memory)
        g.add_node("investigate_log", self._log)
        g.add_node("correlate", self._correlate)
        g.add_node("prosecute", self._prosecute)
        g.add_node("adjudicate", self._adjudicate)
        g.add_node("deepen", self._deepen)
        g.add_node("report", self._report)

        g.set_entry("dispatch")
        g.add_edge("dispatch", "investigate_disk")
        g.add_edge("investigate_disk", "investigate_memory")
        g.add_edge("investigate_memory", "investigate_log")
        g.add_edge("investigate_log", "correlate")
        g.add_edge("correlate", "prosecute")
        g.add_edge("prosecute", "adjudicate")
        g.add_conditional_edges(
            "adjudicate",
            lambda s: getattr(s, "_decision", "done"),
            {"remand": "deepen", "done": "report"},
        )
        g.add_edge("deepen", "correlate")
        g.add_edge("report", END)
        return g.compile(max_steps=64)

    def _build_naive_graph(self):
        g: StateGraph[CaseState] = StateGraph()
        g.add_node("dispatch", self._dispatch)
        g.add_node("investigate_disk", self._disk)
        g.add_node("investigate_memory", self._memory)
        g.add_node("investigate_log", self._log)
        g.add_node("report", self._report)
        g.set_entry("dispatch")
        g.add_edge("dispatch", "investigate_disk")
        g.add_edge("investigate_disk", "investigate_memory")
        g.add_edge("investigate_memory", "investigate_log")
        g.add_edge("investigate_log", "report")
        g.add_edge("report", END)
        return g.compile(max_steps=16)

    # -- run -----------------------------------------------------------------
    def run(self, *, adversarial: bool = True, max_iterations: int = 3) -> TribunalResult:
        state = CaseState(
            case_id=self.case_dir.name,
            max_iterations=max_iterations,
            adversarial=adversarial,
        )
        graph = self._build_graph() if adversarial else self._build_naive_graph()
        state = graph.invoke(state)

        active = state.active()
        struck = [c for c in state.all() if c.confidence is Confidence.STRUCK]
        return TribunalResult(
            case_id=state.case_id,
            adversarial=adversarial,
            iterations=state.iteration,
            findings=[c.to_dict() for c in active],
            struck=[c.to_dict() for c in struck],
            transcript=self.bus.transcript(),
            tool_runs=len(self.audit.exec_ids),
            total_tokens=self.bus.total_tokens,
            graph_path=list(graph.path),
        )
