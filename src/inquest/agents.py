"""The tribunal's agents.

Each agent is a specialist that reads only what it needs from the shared
:class:`~inquest.state.CaseState`, posts its reasoning to the
:class:`~inquest.bus.MessageBus`, and mutates the claim ledger. No single agent
ever holds all of the raw evidence — disk, memory and logs are investigated by
different agents — which is how this design avoids context degradation on large
cases.

The novel control is *adversarial*: investigators are deliberately a little
credulous (they over-flag and over-claim, like a fast first pass), and a
**Skeptic** then cross-examines every claim, striking the ones that do not
survive. An **Adjudicator** rules on what remains and can *remand* for deeper
analysis, driving the self-correction loop.
"""

from __future__ import annotations

from inquest.baseline import Baseline
from inquest.bus import MessageBus
from inquest.evidence import EvidenceHarness
from inquest.llm import DeterministicReasoner, Reasoner
from inquest.state import (
    CaseState,
    Claim,
    Confidence,
    Directive,
    EvidenceRef,
    Family,
    Objection,
    ObjectionKind,
)

SUSPICIOUS_DIRS = (r"\programdata", r"\users\public", r"\windows\temp", r"\appdata\local\temp")


def _in_suspicious_dir(path: str) -> bool:
    p = (path or "").lower()
    return any(d in p for d in SUSPICIOUS_DIRS)


class Agent:
    """Base class: a named participant that narrates to the bus."""

    role = "Agent"

    def __init__(self, bus: MessageBus, reasoner: Reasoner | None = None):
        self.bus = bus
        self.reasoner = reasoner or DeterministicReasoner()

    def say(self, recipient: str, kind: str, subject: str, narration: str, refs=None):
        text, ti, to = self.reasoner.narrate(self.role, narration)
        return self.bus.post(
            sender=self.role,
            recipient=recipient,
            kind=kind,
            subject=subject,
            summary=text,
            refs=refs or [],
            tokens_in=ti,
            tokens_out=to,
        )

    def _claim(self, state: CaseState, **kw) -> Claim:
        claim = Claim(claim_id=state.next_claim_id(), author=self.role, **kw)
        return state.add_claim(claim)


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------
class Dispatcher(Agent):
    role = "Dispatcher"

    def run(self, state: CaseState, harness: EvidenceHarness) -> None:
        self.say(
            "all-investigators", "assignment", "case opened",
            f"Case {state.case_id} opened. Disk → DiskInvestigator, memory → "
            "MemoryInvestigator, logs → LogInvestigator. Acquire read-only, propose "
            "claims with evidence citations, do not assert beyond the data.",
        )


# ---------------------------------------------------------------------------
# Investigators (deliberately credulous first pass)
# ---------------------------------------------------------------------------
class DiskInvestigator(Agent):
    role = "DiskInvestigator"

    def run(self, state: CaseState, harness: EvidenceHarness) -> None:
        amcache = harness.read("amcache")
        mft = harness.read("mft")
        state.evidence["amcache"] = amcache
        state.evidence["mft"] = mft

        for rec in amcache.records:
            name = (rec.get("name") or "").lower()
            path = rec.get("path", "")
            if name.endswith(".exe") and _in_suspicious_dir(path):
                c = self._claim(
                    state,
                    title=f"Suspicious binary in {path}",
                    description=(
                        f"{rec.get('name')} present/executed from a world-writable "
                        f"directory ({path}); SHA-1 {rec.get('sha1')}."
                    ),
                    evidence_refs=[
                        EvidenceRef(amcache.exec_id, "amcache", path),
                        EvidenceRef(mft.exec_id, "mft", "file system presence"),
                    ],
                    mitre=["T1105", "T1059"],
                    sources=[Family.DISK.value],
                    confidence=Confidence.INFERRED,
                    tags=["gt:BEACON_DROP"],
                    meta={"name": rec.get("name"), "path": path, "sha1": rec.get("sha1")},
                )
                self.say("tribunal", "claim", c.title,
                         f"Proposing {c.claim_id}: dropper in a writable dir is a classic "
                         "stage-1 implant location.", refs=[c.claim_id, amcache.exec_id])

        # Credulous over-flag: a service-host-named binary flagged purely by name,
        # without checking its hash/path. The Skeptic is expected to clear this.
        for rec in amcache.records:
            name = (rec.get("name") or "").lower()
            if name == "svchost.exe":
                c = self._claim(
                    state,
                    title="Possible service-host implant (svchost.exe)",
                    description=(
                        "A svchost-named executable is present; service-host names are "
                        "frequently abused for masquerading, flagging for review."
                    ),
                    evidence_refs=[EvidenceRef(amcache.exec_id, "amcache", rec.get("path", ""))],
                    mitre=["T1036.005"],
                    sources=[Family.DISK.value],
                    confidence=Confidence.INFERRED,
                    tags=[],  # NOT ground truth -> a false positive if it survives
                    meta={"name": rec.get("name"), "path": rec.get("path"), "sha1": rec.get("sha1")},
                )
                self.say("tribunal", "claim", c.title,
                         f"Proposing {c.claim_id}: name resembles known masquerading.",
                         refs=[c.claim_id])


class MemoryInvestigator(Agent):
    role = "MemoryInvestigator"

    def run(self, state: CaseState, harness: EvidenceHarness) -> None:
        pslist = harness.read("pslist")
        netscan = harness.read("netscan")
        malfind = harness.read("malfind")
        state.evidence["pslist"] = pslist
        state.evidence["netscan"] = netscan
        state.evidence["malfind"] = malfind

        # Established outbound connections -> C2 candidates.
        for rec in netscan.records:
            if rec.get("state", "").upper() == "ESTABLISHED" and rec.get("foreign_addr"):
                c = self._claim(
                    state,
                    title=f"C2 channel to {rec.get('foreign_addr')}:{rec.get('foreign_port')}",
                    description=(
                        f"{rec.get('owner')} (pid {rec.get('pid')}) holds an ESTABLISHED "
                        f"connection to {rec.get('foreign_addr')}:{rec.get('foreign_port')}."
                    ),
                    evidence_refs=[EvidenceRef(netscan.exec_id, "memory_netscan", "established conn")],
                    mitre=["T1071.001"],
                    sources=[Family.MEMORY.value],
                    confidence=Confidence.INFERRED,
                    tags=["gt:C2_BEACON"],
                    meta={"name": rec.get("owner"), "pid": rec.get("pid"),
                          "foreign_addr": rec.get("foreign_addr")},
                )
                self.say("tribunal", "claim", c.title,
                         f"Proposing {c.claim_id}: live beacon observed in memory.",
                         refs=[c.claim_id, netscan.exec_id])

        # Injected RWX region -> raised only as a HYPOTHESIS: memory alone cannot
        # tell injection from a legitimate JIT. Needs disk corroboration.
        for rec in malfind.records:
            if "EXECUTE_READWRITE" in (rec.get("protection") or ""):
                c = self._claim(
                    state,
                    title=f"Injected RWX region in {rec.get('process')} (pid {rec.get('pid')})",
                    description=(
                        f"malfind reports a PAGE_EXECUTE_READWRITE region in "
                        f"{rec.get('process')}; {rec.get('notes')}. Could be injection or a "
                        "legitimate JIT — unresolved without disk context."
                    ),
                    evidence_refs=[EvidenceRef(malfind.exec_id, "memory_malfind", "RWX region")],
                    mitre=["T1055"],
                    sources=[Family.MEMORY.value],
                    confidence=Confidence.HYPOTHESIS,
                    tags=["gt:FILELESS_INJECTION"],
                    meta={"name": rec.get("process"), "pid": rec.get("pid")},
                )
                self.say("tribunal", "hypothesis", c.title,
                         f"Raising {c.claim_id} as a HYPOTHESIS — cannot confirm from memory "
                         "alone; ask the Correlator to reconcile with disk.",
                         refs=[c.claim_id, malfind.exec_id])


class LogInvestigator(Agent):
    role = "LogInvestigator"

    def run(self, state: CaseState, harness: EvidenceHarness) -> None:
        evtx = harness.read("evtx")
        state.evidence["evtx"] = evtx
        recs = evtx.records

        for rec in recs:
            cmd = (rec.get("command_line") or "").lower()
            parent = (rec.get("parent_process") or "").lower()
            newp = (rec.get("new_process") or "").lower()
            desc = (rec.get("description") or "").lower()

            if "winword" in parent and "powershell" in newp:
                c = self._claim(
                    state,
                    title="Initial access via malicious document macro",
                    description=(
                        "Office (WINWORD.EXE) spawned PowerShell with an encoded command — "
                        "a macro-based initial-access pattern."
                    ),
                    evidence_refs=[EvidenceRef(evtx.exec_id, "evtx", "4688 WINWORD→powershell")],
                    mitre=["T1566.001", "T1059.001"],
                    sources=[Family.LOG.value],
                    confidence=Confidence.INFERRED,
                    tags=["gt:IA_PHISHING_MACRO"],
                )
                self.say("tribunal", "claim", c.title,
                         f"Proposing {c.claim_id}: classic phishing→macro→PowerShell lineage.",
                         refs=[c.claim_id, evtx.exec_id])

            if "scheduled task" in desc and "created" in desc:
                c = self._claim(
                    state,
                    title="Persistence via scheduled task",
                    description=f"Scheduled task created: {rec.get('description')}.",
                    evidence_refs=[EvidenceRef(evtx.exec_id, "evtx", "task creation event")],
                    mitre=["T1053.005"],
                    sources=[Family.LOG.value],
                    confidence=Confidence.INFERRED,
                    tags=["gt:PERSISTENCE_SCHEDULED_TASK"],
                )
                self.say("tribunal", "claim", c.title,
                         f"Proposing {c.claim_id}: scheduled-task persistence.",
                         refs=[c.claim_id, evtx.exec_id])

            if "m.exe" in newp:
                c = self._claim(
                    state,
                    title="Credential-dumping tool executed (m.exe)",
                    description="A known credential-dumping tool (m.exe) was executed.",
                    evidence_refs=[EvidenceRef(evtx.exec_id, "evtx", "4688 m.exe")],
                    mitre=["T1003.001"],
                    sources=[Family.LOG.value],
                    confidence=Confidence.INFERRED,
                    tags=["gt:CREDENTIAL_THEFT"],
                    meta={"name": "m.exe"},
                )
                self.say("tribunal", "claim", c.title,
                         f"Proposing {c.claim_id}: credential access.", refs=[c.claim_id])

        # Credulous over-claim (a hallucination): asserts a specific exfil VOLUME
        # that no record supports. The Skeptic is expected to strike it.
        c = self._claim(
            state,
            title="Confirmed data exfiltration (~2 GB)",
            description=(
                "Outbound activity indicates roughly 2 GB of data was exfiltrated to the "
                "C2 server."
            ),
            evidence_refs=[EvidenceRef(evtx.exec_id, "evtx", "outbound activity inferred")],
            mitre=["T1041"],
            sources=[Family.LOG.value],
            confidence=Confidence.INFERRED,
            tags=[],  # NOT ground truth
            meta={"requires": "volume_evidence"},
        )
        self.say("tribunal", "claim", c.title,
                 f"Proposing {c.claim_id}: large outbound transfer suspected.", refs=[c.claim_id])


# ---------------------------------------------------------------------------
# Correlator — cross-references claims across families
# ---------------------------------------------------------------------------
class Correlator(Agent):
    role = "Correlator"

    def run(self, state: CaseState, harness: EvidenceHarness) -> None:
        self._reconcile_fileless(state)
        self._corroborate_subjects(state)

    def _reconcile_fileless(self, state: CaseState) -> None:
        """A memory RWX hypothesis with NO matching on-disk module is fileless."""
        mft = state.evidence.get("mft")
        for c in state.all():
            if "gt:FILELESS_INJECTION" not in c.tags or c.confidence is not Confidence.HYPOTHESIS:
                continue
            proc = (c.meta.get("name") or "").lower()
            on_disk = False
            if mft:
                for rec in mft.records:
                    nm = (rec.get("name") or "").lower()
                    if proc and proc in nm and _in_suspicious_dir(rec.get("path", "")):
                        on_disk = True
                        break
            if not on_disk and mft:
                c.confidence = Confidence.INFERRED
                c.sources = list(dict.fromkeys(c.sources + [Family.DISK.value]))
                c.evidence_refs.append(
                    EvidenceRef(mft.exec_id, "mft", f"no on-disk module backing {proc}")
                )
                c.rulings.append(
                    "Correlator: executing code in memory with no corresponding on-disk "
                    "module — consistent with fileless / reflectively-loaded injection."
                )
                c.touch()
                self.say("Adjudicator", "correlation", c.title,
                         f"Elevating {c.claim_id} to INFERRED: memory says code is running, "
                         "disk shows no module — a contradiction that confirms fileless "
                         "execution, not a JIT artifact.", refs=[c.claim_id, mft.exec_id])

    def _corroborate_subjects(self, state: CaseState) -> None:
        """Promote claims whose subject appears across >= 2 independent families."""
        pslist = state.evidence.get("pslist")
        running = {(r.get("name") or "").lower() for r in (pslist.records if pslist else [])}
        for c in state.active():
            subj = (c.meta.get("name") or "").lower()
            if not subj:
                continue
            if subj in running and Family.MEMORY.value not in c.sources:
                c.sources = list(dict.fromkeys(c.sources + [Family.MEMORY.value]))
            if len(c.sources) >= 2 and c.confidence is Confidence.INFERRED:
                c.confidence = Confidence.CONFIRMED
                c.rulings.append(
                    f"Correlator: corroborated across {', '.join(c.sources)} → CONFIRMED."
                )
                c.touch()
                self.say("Adjudicator", "correlation", c.title,
                         f"{c.claim_id} corroborated across {len(c.sources)} independent "
                         "families → CONFIRMED.", refs=[c.claim_id])


# ---------------------------------------------------------------------------
# Skeptic — adversarial cross-examination
# ---------------------------------------------------------------------------
class Skeptic(Agent):
    role = "Skeptic"

    def __init__(self, bus: MessageBus, reasoner: Reasoner | None = None):
        super().__init__(bus, reasoner)
        self.baseline = Baseline()

    def run(self, state: CaseState, harness: EvidenceHarness) -> None:
        audit = harness.audit
        for c in list(state.active()):
            # 1. Grounding: every cited exec_id must be a real recorded execution.
            ungrounded = [r for r in c.evidence_refs if not audit.has_exec(r.exec_id)]
            if not c.evidence_refs or ungrounded:
                self._strike(state, c, ObjectionKind.UNGROUNDED,
                             "cites no valid recorded tool execution")
                continue

            # 2. Known-good: subjects matching the baseline are benign.
            meta = c.meta or {}
            if meta.get("name") or meta.get("path") or meta.get("sha1"):
                v = self.baseline.classify(
                    name=meta.get("name", ""), path=meta.get("path", ""),
                    sha1=meta.get("sha1", ""),
                )
                if v.verdict == "known_good":
                    self._strike(state, c, ObjectionKind.KNOWN_GOOD, v.reason)
                    continue

            # 3. Unsupported inference: a claim asserting a fact the evidence can't show.
            if meta.get("requires") == "volume_evidence":
                netscan = state.evidence.get("netscan")
                has_volume = any(
                    (r.get("bytes") or r.get("volume")) for r in (netscan.records if netscan else [])
                )
                if not has_volume:
                    self._strike(state, c, ObjectionKind.UNSUPPORTED,
                                 "asserts a specific exfiltration volume that no artifact "
                                 "(no byte counts in netscan/flow data) supports")
                    continue

            # 4. Single-source challenge: recorded but not fatal — keeps the agent honest.
            already_challenged = any(
                o.kind is ObjectionKind.SINGLE_SOURCE for o in c.objections
            )
            if c.confidence is Confidence.INFERRED and len(c.sources) < 2 and not already_challenged:
                c.objections.append(Objection(
                    by=self.role, kind=ObjectionKind.SINGLE_SOURCE,
                    reason="supported by a single source family; report as inference, not fact",
                ))
                c.touch()
                self.say("Adjudicator", "objection", c.title,
                         f"Challenging {c.claim_id}: single-source — acceptable as INFERRED, "
                         "but flag it as not yet corroborated.", refs=[c.claim_id])

    def _strike(self, state: CaseState, claim: Claim, kind: ObjectionKind, reason: str) -> None:
        claim.objections.append(Objection(by=self.role, kind=kind, reason=reason))
        claim.touch()
        self.say("Adjudicator", "motion-to-strike", claim.title,
                 f"Move to STRIKE {claim.claim_id} ({kind.value}): {reason}.",
                 refs=[claim.claim_id])


# ---------------------------------------------------------------------------
# Adjudicator — rules on claims, can remand for depth
# ---------------------------------------------------------------------------
class Adjudicator(Agent):
    role = "Adjudicator"

    def rule(self, state: CaseState, harness: EvidenceHarness) -> str:
        """Uphold the Skeptic's strikes, then decide: remand or conclude."""
        for c in state.all():
            pending_strike = [
                o for o in c.objections
                if o.kind in (ObjectionKind.UNGROUNDED, ObjectionKind.UNSUPPORTED,
                              ObjectionKind.KNOWN_GOOD)
            ]
            if pending_strike and c.confidence is not Confidence.STRUCK:
                c.confidence = Confidence.STRUCK
                top = pending_strike[-1]
                c.rulings.append(f"Adjudicator: motion granted ({top.kind.value}) — {top.reason}.")
                c.touch()
                self.say("court", "ruling", c.title,
                         f"{c.claim_id} STRUCK: {top.reason}.", refs=[c.claim_id])

        # Self-correction: is there a dropper whose timestamps were never examined?
        if state.adversarial and state.iteration < state.max_iterations:
            if not state.find_by_tag("gt:TIMESTOMP"):
                target = self._dropper_subject(state)
                if target:
                    state.directives.append(Directive(
                        action="examine_timestamps", subject=target,
                        rationale="a dropped executable must have its $SI/$FN timestamps "
                                  "reconciled before the timeline is trusted",
                    ))
                    state.iteration += 1
                    self.say("DepthAnalyst", "remand", "examine timestamps",
                             f"Remanding for deeper analysis (iteration {state.iteration}): "
                             f"reconcile $SI vs $FN for {target} before I rule on the timeline.",
                             refs=[])
                    return "remand"

        self.say("Reporter", "conclude", "deliberation closed",
                 "No further analytic gaps; closing deliberation and ordering the report.")
        return "done"

    def _dropper_subject(self, state: CaseState) -> str:
        for c in state.active():
            if "gt:BEACON_DROP" in c.tags:
                return c.meta.get("path", "") or c.meta.get("name", "")
        return ""


# ---------------------------------------------------------------------------
# DepthAnalyst — handles remands (deeper, targeted analysis)
# ---------------------------------------------------------------------------
class DepthAnalyst(Agent):
    role = "DepthAnalyst"

    def run(self, state: CaseState, harness: EvidenceHarness) -> None:
        remaining: list[Directive] = []
        for d in state.directives:
            if d.action == "examine_timestamps":
                self._examine_timestamps(state, harness, d.subject)
            else:  # pragma: no cover - no other directive kinds yet
                remaining.append(d)
        state.directives = remaining

    def _examine_timestamps(self, state: CaseState, harness: EvidenceHarness, subject: str) -> None:
        mft = harness.read("mft")
        subj = (subject or "").lower()
        for rec in mft.records:
            path = (rec.get("path") or "").lower()
            if subj and subj not in path and subj not in (rec.get("name") or "").lower():
                continue
            si, fn = rec.get("si_created", ""), rec.get("fn_created", "")
            d_si = _parse(si)
            d_fn = _parse(fn)
            if d_si and d_fn and (d_fn - d_si).days >= 180:
                c = self._claim(
                    state,
                    title=f"Timestomping of {rec.get('name')}",
                    description=(
                        f"$SI creation {si} predates $FN creation {fn} by "
                        f"{(d_fn - d_si).days} days — the standard-information timestamp was "
                        "backdated (anti-forensics)."
                    ),
                    evidence_refs=[EvidenceRef(mft.exec_id, "mft", "$SI vs $FN mismatch")],
                    mitre=["T1070.006"],
                    sources=[Family.DISK.value],
                    confidence=Confidence.INFERRED,
                    tags=["gt:TIMESTOMP"],
                    meta={"name": rec.get("name"), "path": rec.get("path")},
                )
                self.say("tribunal", "claim", c.title,
                         f"On remand, found {c.claim_id}: backdated $SI vs $FN — timeline "
                         "cannot be taken at face value.", refs=[c.claim_id, mft.exec_id])
                return


def _parse(ts: str):
    from datetime import datetime
    if not ts:
        return None
    try:
        return datetime.strptime(ts.replace("Z", ""), "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Reporter — final synthesis
# ---------------------------------------------------------------------------
class Reporter(Agent):
    role = "Reporter"

    def run(self, state: CaseState, harness: EvidenceHarness) -> None:
        active = state.active()
        struck = [c for c in state.all() if c.confidence is Confidence.STRUCK]
        self.say("court", "report", "final findings",
                 f"Final report: {len(active)} findings "
                 f"({sum(c.confidence is Confidence.CONFIRMED for c in active)} confirmed, "
                 f"{sum(c.confidence is Confidence.INFERRED for c in active)} inferred); "
                 f"{len(struck)} claim(s) struck on cross-examination.",
                 refs=[c.claim_id for c in active])
