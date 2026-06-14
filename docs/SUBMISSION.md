# Submission write-up (Devpost story) & judging-criteria map

## Inspiration

We kept circling one uncomfortable fact about "AI for DFIR": a single agent with a
prompt is its own judge, jury and witness. It decides what to look at, what it
found, and how sure it is — with nothing to push back. So it hallucinates tidy
conclusions, it forgets the front of a huge evidence dump as its context fills,
and left alone it loops or locks onto a wrong theory. The way a real incident
team avoids those traps isn't a better individual — it's *process*: people with
different specialities, someone whose job is to poke holes, and a lead who refuses
to sign off while a question is open. We wanted to build that process out of
agents.

## What it does

**Inquest** is a multi-agent system that triages a compromised Windows host as an
adversarial **tribunal**:

- Three **investigators** work different evidence — disk, memory, logs — in
  isolation, so no single agent ever holds the whole case (this is also how it
  sidesteps context-window collapse).
- A **Correlator** cross-references their claims across families and elevates the
  hard ones — e.g. *code running in memory with no module on disk* is the
  contradiction that confirms fileless injection.
- A **Skeptic** cross-examines every claim and **moves to strike** the ones that
  cite no real tool run, match a known-good baseline, or assert facts the data
  can't show.
- An **Adjudicator** rules on the strikes and can **remand** the case for deeper
  analysis — sending a **DepthAnalyst** to reconcile `$SI`/`$FN` timestamps before
  it will rule on the timeline.
- Every agent-to-agent message is logged with a timestamp and token cost; every
  finding cites the `exec_id` of the tool run behind it; `CONFIRMED` requires two
  independent evidence families.
- A **reproducible benchmark** proves it: on the bundled case, F1 goes 0.71 → 1.00
  and hallucination rate 0.29 → 0.00 when adversarial review is switched on — same
  agents, same evidence.

## How we built it

A stdlib-only Python core (so the demo and benchmark run anywhere with zero
dependencies) on a tiny **LangGraph-compatible** state-graph engine we wrote to
keep it dependency-free; porting to real LangGraph is mechanical and shipped
behind an optional extra. The pieces: an `EvidenceHarness` (read-only,
allow-listed tools, parses raw output into compact records and assigns an
`exec_id`), nine specialist agents, a `MessageBus` that *is* the audit trail, a
shared `CaseState` claim ledger, and a `Tribunal` that wires the agents into the
graph. The graph engine enforces a hard `max_steps` cap so the loop can't run
away. We shipped a synthetic-but-consistent intrusion (`HRWS09`) with documented
ground truth, plus 40 tests — including one that proves a cyclic graph aborts
instead of looping forever.

## Challenges

Making the investigators *credulous enough to be wrong* in realistic ways — a
name-only false positive, an over-confident exfil-volume claim, a hypothesis that
needs cross-family corroboration — without the case feeling contrived. And drawing
an honest line between guardrails that are **architectural** (read-only evidence,
checkable grounding, the step cap — these always hold) and guardrails that are
**emergent** from the debate (cross-examination catches hallucinations *very*
well, but statistically, not absolutely). We decided to state that distinction
plainly rather than oversell the debate.

## Accomplishments

- Accuracy that comes from *structure* — agents disagreeing — not from a bigger
  model, demonstrated on identical inputs.
- A self-correction loop with a real judicial flavour: strike, preserve the struck
  claim with its reason, remand, re-deliberate, reach a fixed point.
- A full, replayable agent-to-agent transcript as the explainability artifact.
- Runs in under a minute, zero dependencies, yet plugs into Claude Code as a real
  MCP server.

## What we learned

For multi-agent forensics, the leverage isn't smarter agents — it's **putting them
in conflict** and giving one of them subpoena power to demand more analysis.
Decomposing the work also made the reasoning legible: the transcript *is* the
explanation.

## What's next

Back the known-good baseline with the NSRL; add more cases and a multi-host
correlation tribunal; let the DepthAnalyst pull additional artifacts on remand;
emit findings as MITRE ATT&CK Navigator layers.

---

## Judging-criteria map

| Criterion | Where Inquest earns it |
| --- | --- |
| **Autonomous execution quality** (tiebreaker) | The full tribunal graph runs unattended: dispatch → parallel investigation → correlate → cross-examine → adjudicate → **remand → deepen → re-deliberate** → report, terminating at a fixed point. Toggleable (`--naive`) for direct comparison. |
| **Forensic accuracy** (confirmed vs inferred) | Explicit confidence tiers; `CONFIRMED` requires ≥2 independent source families (Correlator rule). Reproducible benchmark: precision/recall/F1 = 1.0, hallucination 0.0 vs a 0.71/0.29 naive baseline. |
| **Evidence integrity / safety** | Agents reach evidence only through a read-only `EvidenceHarness` — no shell, no write, no network. Spoliation has no code path. Findings must cite a recorded `exec_id`. |
| **Context management** | Disk/memory/log evidence is investigated by *different* agents over parsed, compact records — no single context window holds the whole case. Addresses context-window overload structurally. |
| **Audit trail / explainability** | Every agent-to-agent message is logged (timestamp, refs, tokens) and every finding traces to its `exec_id`. The debate transcript is the explanation. Samples in `logs/`. |
| **Innovation / reproducibility** | Adversarial multi-agent debate (cross-examination + remand) as the accuracy mechanism; an honest architectural-vs-emergent guardrail taxonomy; a synthetic case + ground truth + benchmark anyone can rerun offline for identical numbers. |

## Built with

Python (stdlib), a LangGraph-compatible state-graph engine (real LangGraph behind
an optional extra), the Model Context Protocol (`mcp` FastMCP, optional), pytest.
Designed to run against SIFT-workstation tooling (MFTECmd, AmcacheParser, PECmd,
EvtxECmd, Volatility 3) in live mode.

## Try it

See [TRY_IT_OUT.md](TRY_IT_OUT.md). TL;DR:
```powershell
$env:PYTHONPATH = "src"
python -m inquest.cli investigate
python -m inquest.benchmark
python -m pytest -q
```
