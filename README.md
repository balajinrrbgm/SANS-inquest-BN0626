# Inquest — an adversarial multi-agent DFIR tribunal for "Find Evil"

> *Inquest* (an official inquiry that weighs evidence and cross-examines).
> A **multi-agent** system that triages a compromised host the way a real IR
> team does — specialists investigate in parallel, a prosecutor cross-examines
> every claim, and a judge can send the case back for deeper analysis. The two
> failure modes the judges care about most — **hallucinated findings** and
> **runaway/over-confident agents** — are caught by *structured debate between
> agents*, not by a hopeful prompt.

**SANS "Find Evil!" Hackathon submission — Approach #3 (multi-agent framework).**

---

## The problem (and why one clever agent isn't enough)

The baseline approach to "agentic DFIR" is a single model in a loop with a SIFT
shell and a prompt that says *be careful and don't make things up.* On a real
case that breaks in three ways:

1. **Hallucination.** A lone model fills gaps with tidy, confident prose the
   evidence never supported. In forensics an unsupported "finding" is the thing
   that gets a case thrown out.
2. **Context collapse.** One agent holding every artifact — disk image, memory
   dump, gigabytes of logs — degrades as the window fills. Early evidence is
   silently forgotten.
3. **Runaway loops.** An autonomous agent with no external check keeps "analyzing"
   in circles, or commits to a wrong theory and never revisits it.

Inquest answers all three with **adversarial collaboration**: no single agent is
trusted, no single agent holds all the evidence, and no agent gets the last word
— the *tribunal* does.

## How Inquest is different

| Concern | Single-agent baseline | **Inquest (tribunal)** |
| --- | --- | --- |
| Hallucinated findings | hope / a careful prompt | A dedicated **Skeptic** agent cross-examines every claim and **moves to strike** any that cite no real tool run, match a known-good baseline, or assert facts the data can't show. An **Adjudicator** rules. Hallucinations die in *debate*. |
| "Confirmed" vs a guess | undifferentiated prose | Explicit confidence tiers (`HYPOTHESIS`/`INFERRED`/`CONFIRMED`/`STRUCK`). `CONFIRMED` requires corroboration across **≥2 independent evidence families** (disk/log/memory), enforced by the **Correlator**. |
| First-pass mistakes shipped as final | yes | The Adjudicator can **remand** the case — a self-correction loop that dispatches a **DepthAnalyst** for targeted deeper analysis (e.g. `$SI`/`$FN` timestomp reconciliation) before ruling. |
| Context-window collapse | one agent holds everything | **Context isolation**: disk, memory and logs are investigated by *different* agents over compact, parsed records. No agent ever holds all the raw evidence. |
| Runaway agent loops | unbounded | The graph engine enforces a hard **`max_steps` cap**; the tribunal provably **reaches a fixed point** (test-verified). |
| Evidence integrity | a shell can write/delete | Agents touch evidence only through a read-only **EvidenceHarness** (allow-listed tool keys, no shell, evidence opened read-only). |
| Explainability | a single opaque transcript | Every **agent-to-agent message** is logged with timestamp, references and token cost; every claim cites the `exec_id` of the tool run behind it. Full, replayable record. |
| "Trust me, it works" | — | A **reproducible accuracy benchmark** (naive single pass vs the tribunal) on a documented synthetic case, runnable offline with zero third-party deps. |

## Headline result (reproducible: `python -m inquest.benchmark`)

On the bundled synthetic case `HRWS09`, the **same agents** run with adversarial
review turned **off** (naive single pass) vs **on** (the full tribunal):

| | TP | FP | FN | Precision | Recall | F1 | Hallucination |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Naive single pass | 5 | 2 | 2 | 0.714 | 0.714 | 0.714 | 0.286 |
| **Inquest tribunal** | **7** | **0** | **0** | **1.00** | **1.00** | **1.00** | **0.00** |

The naive pass over-flags a benign `svchost.exe`, asserts a fabricated "~2 GB
exfiltration," misses the **fileless injection** (it sat as an unresolved
hypothesis), and never finds the **timestomp**. The tribunal: the Correlator
elevates the fileless hypothesis (running code with *no on-disk module* — a
contradiction), the Skeptic strikes both false positives, and the Adjudicator
remands for the timestomp — ending at precision/recall = 1.0.

## Quick start (under a minute, no dependencies)

```powershell
# from the repo root — pure standard library, simulation mode
$env:PYTHONPATH = "src"
python -m inquest.cli investigate      # findings + the full agent debate transcript
python -m inquest.benchmark            # the accuracy table above
python -m pytest -q                    # 40 tests, incl. the runaway-loop cap
```

Compare the two modes directly:

```powershell
python -m inquest.cli investigate --naive   # the credulous first pass (with its mistakes)
python -m inquest.cli investigate           # the adversarial tribunal (clean)
```

Or install it and use the console script:

```powershell
pip install -e .
inquest investigate
inquest benchmark
```

To drive it from **Claude Code** / any MCP client as a real server:

```powershell
pip install -e ".[mcp]"
# .mcp.json + claude/CLAUDE.md + claude/settings.json are included; see docs/TRY_IT_OUT.md
```

## The tribunal at a glance

```
                         ┌──────────────┐
                         │  Dispatcher  │  assigns the case
                         └──────┬───────┘
        ┌───────────────┬───────┴────────┬───────────────┐
        ▼               ▼                ▼                 (context isolation:
┌──────────────┐ ┌──────────────┐ ┌──────────────┐         each specialist sees
│DiskInvestig. │ │MemoryInvestig│ │ LogInvestig. │         only its own evidence)
└──────┬───────┘ └──────┬───────┘ └──────┬───────┘
       └────────────────┼────────────────┘
                        ▼
                 ┌──────────────┐   cross-references claims across families
                 │  Correlator  │   (≥2 families ⇒ CONFIRMED; elevates fileless)
                 └──────┬───────┘
                        ▼
                 ┌──────────────┐   moves to strike ungrounded / known-good /
                 │   Skeptic    │   unsupported claims  (the prosecutor)
                 └──────┬───────┘
                        ▼
                 ┌──────────────┐   upholds strikes; remand or conclude
                 │ Adjudicator  │──────────────┐
                 └──────┬───────┘              │ remand
                        │ done                 ▼
                        │              ┌──────────────┐  targeted deeper analysis
                        │              │ DepthAnalyst │  (→ back to Correlator)
                        │              └──────────────┘
                        ▼
                 ┌──────────────┐
                 │   Reporter   │  confidence-rated, evidence-cited findings
                 └──────────────┘
```

Full diagram, trust boundaries, the LangGraph-compatible engine, and the
**emergent (debate-based) vs. architectural guardrails** distinction are in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Repository map

| Path | What it is |
| --- | --- |
| [src/inquest/](src/inquest/) | The engine (stdlib-only core; `mcp` / `langgraph` are optional extras) |
| [src/inquest/agents.py](src/inquest/agents.py) | The nine tribunal agents (investigators, Correlator, Skeptic, Adjudicator, DepthAnalyst, Reporter) |
| [src/inquest/graph.py](src/inquest/graph.py) | The dependency-free, LangGraph-shaped state-graph engine (with the `max_steps` cap) |
| [src/inquest/bus.py](src/inquest/bus.py) | The agent-to-agent message bus (timestamps + token accounting) |
| [fixtures/case_hrws09/](fixtures/case_hrws09/) | Synthetic but internally-consistent intrusion + simulated tool output |
| [fixtures/ground_truth/](fixtures/ground_truth/) | Documented ground truth used by the benchmark |
| [tests/](tests/) | 40 tests, including the runaway-loop cap and the exact benchmark numbers |
| [logs/sample_agent_messages.jsonl](logs/sample_agent_messages.jsonl) | A real captured agent-to-agent transcript from one investigation |
| [logs/sample_exec_audit.jsonl](logs/sample_exec_audit.jsonl) | The matching tool-execution chain of custody |
| [claude/](claude/) | `CLAUDE.md` operating instructions + `settings.json` permissions |
| [.mcp.json](.mcp.json) | MCP server registration for Claude Code |
| [docs/](docs/) | The eight submission documents (see below) |

## Submission documents

1. **This README** — overview & quick start.
2. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — design, trust boundaries, guardrail taxonomy, LangGraph mapping.
3. [docs/ACCURACY_REPORT.md](docs/ACCURACY_REPORT.md) — methodology + reproducible numbers.
4. [docs/DATASET.md](docs/DATASET.md) — the synthetic case, how it was built, and why it's safe.
5. [docs/TRY_IT_OUT.md](docs/TRY_IT_OUT.md) — step-by-step, incl. Claude Code wiring.
6. [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) — the 5-minute demo-video script.
7. [docs/SUBMISSION.md](docs/SUBMISSION.md) — Devpost write-up / story & judging-criteria map.
8. [logs/sample_agent_messages.jsonl](logs/sample_agent_messages.jsonl) — sample multi-agent execution log.

## Relationship to Veritas

Inquest is a deliberately different take from our **Veritas MCP** submission
(Approach #2). Veritas makes hallucination impossible by *rejecting* ungrounded
findings at a single hardened API boundary. Inquest instead lets specialized
agents *argue*, and kills bad findings through cross-examination and judicial
review — the multi-agent answer to the same problem. They are complementary
demonstrations, not the same engine reskinned.

## License

MIT — see [LICENSE](LICENSE). All bundled case data is synthetic; no real systems,
persons, or indicators are represented.
