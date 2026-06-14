# Architecture

Inquest is a **multi-agent framework** (hackathon Approach #3). The design thesis
is simple: *do not trust any single agent.* Trustworthiness comes from the
**structure of the collaboration** — division of labour, cross-examination, and
judicial review — not from a clever prompt or a single hardened API.

---

## 1. The agents

Nine specialized agents, each with a narrow remit. None of them sees the whole
case; that is intentional (see §3, context isolation).

| Agent | Role | Reads | Produces |
| --- | --- | --- | --- |
| **Dispatcher** | Opens the case and assigns work | — | the opening bus message |
| **DiskInvestigator** | Disk artifacts | Amcache, $MFT | dropper / masquerade claims |
| **MemoryInvestigator** | Memory artifacts | pslist, netscan, malfind | C2 + injection claims |
| **LogInvestigator** | Event logs | Security EVTX | initial-access, persistence, cred-theft claims |
| **Correlator** | Cross-references claims across families | the claim ledger + parsed evidence | promotions to `CONFIRMED`; elevation of the fileless hypothesis |
| **Skeptic** | Adversarial cross-examination (the "prosecutor") | the claim ledger + audit log + baseline | motions to strike; single-source objections |
| **Adjudicator** | Rules on claims; decides remand vs. conclude | the claim ledger | rulings (`STRUCK`); remand directives |
| **DepthAnalyst** | Handles remands with targeted deeper analysis | whatever a directive requires | timestomp finding ($SI vs $FN) |
| **Reporter** | Final synthesis | the surviving claims | the report summary |

The investigators are deliberately **a little credulous** — they over-flag and
over-claim, the way a fast first pass does. That is not a bug: it is what gives
the Skeptic something to cross-examine, and it is exactly the behaviour the
benchmark's "naive" mode exposes.

## 2. The control flow (a state graph)

```mermaid
flowchart TD
    D[Dispatcher] --> DI[DiskInvestigator]
    DI --> MI[MemoryInvestigator]
    MI --> LI[LogInvestigator]
    LI --> C[Correlator]
    C --> P[Skeptic / prosecute]
    P --> A{Adjudicator}
    A -- remand --> DA[DepthAnalyst]
    DA --> C
    A -- done --> R[Reporter]
    R --> END([END])
```

* **Adversarial mode** runs the whole graph, including the `correlate → prosecute
  → adjudicate` review and the remand loop.
* **Naive mode** runs only `dispatch → investigators → report`. The *same agent
  code* produces the credulous first pass — which is what makes the benchmark a
  fair, like-for-like comparison (see [ACCURACY_REPORT.md](ACCURACY_REPORT.md)).

The remand edge (`Adjudicator → DepthAnalyst → Correlator`) is the
**self-correction loop**: the judge refuses to rule while an analytic gap remains
(here, un-reconciled `$SI`/`$FN` timestamps on a dropped binary), sends the case
back, and only then concludes.

### The graph engine

Multi-agent submissions are expected to use a framework such as LangGraph. To
keep Inquest reproducible offline with **zero third-party dependencies**, we ship
a tiny engine ([graph.py](../src/inquest/graph.py)) whose API deliberately
mirrors LangGraph's: `add_node`, `add_edge`, `add_conditional_edges`,
`set_entry`, `compile`, `invoke`. Porting the node functions to real LangGraph is
mechanical, and an adapter lives behind the optional `langgraph` extra.

Crucially, `compile(max_steps=N)` enforces a **hard step cap**. A cyclic graph
that never reaches `END` raises rather than looping forever — directly addressing
the runaway-agent failure mode the brief warns about. This is covered by
`tests/test_graph.py::test_max_steps_caps_runaway_loop`.

## 3. Trust boundaries

```
┌──────────────────────────── Evidence (read-only) ─────────────────────────────┐
│  fixtures/case_hrws09/sim/*  — opened read-only, never written, never mounted RW │
└───────────────────────────────────┬────────────────────────────────────────────┘
                                     │  the ONLY path to evidence
                                     ▼
                        ┌────────────────────────────┐
                        │      EvidenceHarness        │  allow-listed tool keys only;
                        │  (no shell, no write, no    │  parses raw → compact records;
                        │   network; logs every read) │  assigns a stable exec_id
                        └─────────────┬───────────────┘
                                      ▼
   ┌──────────────── the claim ledger (shared CaseState) ─────────────────┐
   │  investigators add claims ─► Correlator mutates ─► Skeptic objects ─► │
   │  Adjudicator rules.  Agents NEVER call each other directly; they post │
   │  to the MessageBus and read/modify the ledger — every interaction is  │
   │  observable and replayable.                                           │
   └───────────────────────────────────────────────────────────────────────┘
                                      │ writes ONLY to:
                                      ▼
                         analysis/   (agent_messages.jsonl, exec_audit.jsonl)
```

Two boundaries matter:

1. **Evidence is read-only.** Agents cannot reach the filesystem directly — only
   through `EvidenceHarness`, which exposes a fixed allow-list of read-only tool
   keys (no shell, no write, no network) and opens evidence read-only. Output is
   parsed and hashed before any agent sees it.
2. **Agents are decoupled.** No agent calls another. They communicate only by
   posting to the `MessageBus` and by reading/mutating the shared claim ledger.
   That is what makes the whole deliberation auditable.

## 4. Guardrails: emergent vs. architectural

This is the distinction the brief asks for, applied honestly to a multi-agent
design.

**Architectural guardrails** — hold no matter what any model does:

* **Read-only evidence surface.** There is no tool that writes, deletes, mounts
  read-write, or reaches the network. Spoliation has no code path.
* **Grounding is checkable.** Every claim cites `exec_id`s; the Skeptic verifies
  each against the append-only audit log and strikes any that don't resolve.
* **The `max_steps` cap.** A structural ceiling on iterations; the loop cannot run
  away.
* **Confidence rules.** `CONFIRMED` *requires* ≥2 independent families — a
  mechanical rule in the Correlator, not a matter of model opinion.

**Emergent / debate-based guardrails** — properties that arise from the
*structure of the collaboration* rather than a single hard check:

* **Cross-examination.** The Skeptic's job is to attack claims; a hallucination
  survives only if it withstands a dedicated adversary. This is the multi-agent
  analogue of Veritas's API-level rejection — accuracy emerges from conflict
  between agents instead of from one gatekeeper.
* **Context isolation.** Because disk, memory and logs go to *different* agents,
  no single context window holds the whole case, so the "model forgets the start
  of a huge dump" failure mode is structurally diminished.
* **Self-correction via remand.** The Adjudicator's willingness to send the case
  back is what converts a missed timestomp into a found one.

We are explicit that the debate-based guardrails are *emergent*: they make the
system markedly more accurate (see the benchmark) but, unlike the read-only
surface, they are statistical rather than absolute. That is precisely why the
**architectural** guardrails exist underneath them — so that even if the agents
were to collude on a wrong theory, they still *cannot* alter evidence or cite a
tool run that never happened.

## 5. Determinism, and where a real LLM plugs in

The agent *logic* (what to flag, what to strike, what to remand) is deterministic
Python, so the benchmark is byte-for-byte reproducible and the tests can assert
exact numbers. The LLM seam is the `Reasoner` protocol
([llm.py](../src/inquest/llm.py)): in the default `DeterministicReasoner` the
narration is templated and token usage is estimated; swapping in a real model
changes only the *prose* the agents post to the bus, never the rulings. This lets
us demonstrate trustworthy behaviour without making the demo depend on a network
call or a specific model — and still account for tokens on the bus exactly as a
live run would.

## 6. Data model

* `Claim` — a candidate finding: id, author, title, description, `evidence_refs`
  (each an `exec_id` + artifact), MITRE techniques, `sources` (families),
  `confidence`, `objections`, `rulings`, `tags`, and a `meta` bag the Skeptic
  reads (subject name/path/sha1, or `requires`).
* `Confidence` — `HYPOTHESIS` → `INFERRED` → `CONFIRMED`, plus `DISPUTED` and the
  terminal `STRUCK` (kept, with its reason, for the audit trail).
* `Message` — one agent-to-agent communication on the bus: seq, timestamp,
  sender, recipient, kind, subject, summary, refs, and token counts.
* `CaseState` — the single shared object every agent reads and mutates; carries
  the claim ledger, parsed evidence, remand directives, and the iteration counter.

## 7. Mapping to real SIFT tooling

In simulation mode the `EvidenceHarness` reads pre-captured tool output from
`fixtures/case_hrws09/sim/`. In live mode the same allow-listed tool keys map to
real read-only SIFT binaries — MFTECmd, AmcacheParser, PECmd, EvtxECmd, and
Volatility 3 (`windows.pslist` / `windows.netscan` / `windows.malfind`) — invoked
with `shell=False`. The parsers, the agents, the debate, and the audit trail are
identical in both modes.
