# Accuracy report

**Claim:** structured adversarial review between agents — cross-examination,
cross-family corroboration, and remand-driven self-correction — measurably
improves forensic accuracy over the same agents run as a single credulous pass.

Everything below is reproduced by:

```powershell
$env:PYTHONPATH = "src"
python -m inquest.benchmark
```

## Method

The benchmark runs the **same agents over the same evidence twice**:

* **Naive single pass** — `dispatch → investigators → report`. The credulous
  first pass, with no Correlator, Skeptic, Adjudicator or DepthAnalyst.
* **Adversarial tribunal** — the full graph, including cross-examination and the
  remand loop.

Both are scored against documented ground truth in
[fixtures/ground_truth/case_hrws09.json](../fixtures/ground_truth/case_hrws09.json),
which lists 7 true findings (keyed) plus one benign artifact that must **not** be
flagged. A reported finding counts as a **true positive** only if it carries the
`gt:<KEY>` tag of a real finding; anything else is a **false positive**
(hallucination); a real finding never reported is a **false negative**.

Metrics: precision = TP/(TP+FP); recall = TP/(TP+FN); F1 = harmonic mean;
hallucination rate = FP / (reported findings).

## Results (case HRWS09)

| Mode | TP | FP | FN | Precision | Recall | F1 | Hallucination |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Naive single pass | 5 | 2 | 2 | 0.714 | 0.714 | 0.714 | 0.286 |
| **Adversarial tribunal** | **7** | **0** | **0** | **1.000** | **1.000** | **1.000** | **0.000** |

**Delta:** F1 +0.286, recall +0.286, precision +0.286, hallucination −0.286.
The tribunal reaches its verdict after **1 remand iteration** (the Adjudicator
sends the case back to the DepthAnalyst once), with the full agent-to-agent
transcript recorded.

## What the naive pass gets wrong, and how the tribunal fixes it

The 7 ground-truth findings: `IA_PHISHING_MACRO`, `BEACON_DROP`,
`PERSISTENCE_SCHEDULED_TASK`, `CREDENTIAL_THEFT`, `C2_BEACON`,
`FILELESS_INJECTION`, `TIMESTOMP`.

**Naive pass: 5 true, 2 false, 2 missed.**

| Error | Why it happens (naive) | How the tribunal corrects it |
| --- | --- | --- |
| **FP:** "Possible service-host implant (svchost.exe)" | The DiskInvestigator flags `svchost.exe` purely by name. | The **Skeptic** matches its SHA-1 against the known-good baseline and moves to strike; the **Adjudicator** upholds it → `STRUCK`. |
| **FP:** "Confirmed data exfiltration (~2 GB)" | The LogInvestigator asserts a specific volume that no artifact supports. | The **Skeptic** sees the claim `requires` volume evidence, finds no byte counts in netscan, and strikes it as `UNSUPPORTED`. |
| **FN:** `FILELESS_INJECTION` | Raised by the MemoryInvestigator only as a `HYPOTHESIS` (memory alone can't tell injection from a JIT), so the naive report drops it. | The **Correlator** sees executing code with *no matching on-disk module* — a contradiction — and elevates the hypothesis to `INFERRED`. |
| **FN:** `TIMESTOMP` | Never investigated; timeline-only analysis trusts the `$SI` timestamps. | The **Adjudicator remands**; the **DepthAnalyst** compares `$SI` vs `$FN`, finds a multi-year backdating, and reports the timestomp. |

The tribunal therefore ends with all 7 true findings, both false positives
struck (and preserved in the record with their strike reason), and zero
hallucinations.

## The two "senior-vs-junior" traps

The case is built around two mistakes that separate a senior analyst from a fast
tool-runner, and the benchmark shows the tribunal clearing both:

1. **The benign look-alike.** A legitimate `C:\Windows\System32\svchost.exe`
   (known-good SHA-1) sits next to the malicious `C:\ProgramData\svch0st.exe`.
   Name-only flagging produces a false positive; baseline-aware cross-examination
   clears the real one while keeping the impostor.
2. **The anti-forensic timestamp.** The dropper's `$SI` creation time is
   backdated years before its `$FN` time. Timeline-only analysis is fooled; the
   remand-driven `$SI`/`$FN` reconciliation is not.

## Why this is a fair comparison

Both modes use the **same agents, same parsers, same evidence, same scoring**.
The only variable is whether the adversarial review stages run. That isolates the
contribution of the multi-agent structure itself, rather than confounding it with
a better model or different inputs. The agent logic is deterministic, so anyone
re-running the benchmark gets these exact numbers.

## Honest limitations

* One bundled case. The numbers demonstrate the *mechanism*; they are not a claim
  of generalized real-world accuracy. The framework is built to take more cases.
* The known-good baseline is a small illustrative set; production use would back
  it with the NSRL or an org gold image.
* Debate-based guardrails are statistical, not absolute — which is why the
  architectural read-only/grounding guarantees sit underneath them (see
  [ARCHITECTURE.md](ARCHITECTURE.md) §4).
