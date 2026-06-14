# Demo script (5 minutes)

A tight, reproducible walkthrough for the submission video. Times are guides.

---

## 0:00–0:30 — The problem

> "Agentic DFIR today is one model, one shell, one hopeful prompt. It hallucinates
> findings, it forgets the start of a huge evidence dump, and with no external
> check it loops or commits to a wrong theory. In forensics, a confident wrong
> answer gets the case thrown out."

> "Inquest takes a different tack: don't trust any single agent. Run a *tribunal* —
> specialists investigate, a skeptic cross-examines every claim, and a judge can
> send the case back for deeper analysis."

## 0:30–1:15 — The naive pass (show the mistakes)

```powershell
$env:PYTHONPATH = "src"
python -m inquest.cli investigate --naive
```

Point at the output:

> "Same agents, single pass. It finds real activity — but it also flags a
> *legitimate* svchost.exe purely by name, and it asserts a fabricated '~2 GB
> exfiltration' that no artifact supports. And it *misses* two things: the
> fileless injection it could only raise as a hypothesis, and a timestomp it never
> went looking for. Two false positives, two misses."

## 1:15–3:00 — The tribunal (show the debate)

```powershell
python -m inquest.cli investigate
```

Walk the `DEBATE TRANSCRIPT`:

> "Now the full tribunal. Watch the agents argue."

* **Correlator** → *"executing code in memory with no on-disk module — that
  contradiction confirms fileless execution, not a JIT."* → elevates the hypothesis.
* **Skeptic** → *"move to strike svchost — its SHA-1 matches the known-good
  baseline"* and *"move to strike the exfil claim — no byte counts support a
  volume."*
* **Adjudicator** → upholds both strikes, then *"remanding: reconcile `$SI` vs
  `$FN` before I rule on the timeline."*
* **DepthAnalyst** → *"on remand, found the timestomp — `$SI` backdated years
  before `$FN`."*

> "Two false positives struck — and preserved in the record with the reason. Two
> missing findings recovered. The result is seven findings, every one citing the
> tool run behind it, with confidence tiers — `CONFIRMED` only where two
> independent evidence families agree."

## 3:00–4:00 — The proof

```powershell
python -m inquest.benchmark
```

> "Same agents, same evidence, adversarial review off vs on. Naive: F1 0.71,
> hallucination rate 0.29. Tribunal: F1 1.0, hallucination 0.0. The improvement is
> the *structure* — cross-examination and remand — not a bigger model."

```powershell
python -m pytest -q
```

> "Forty tests. Including one that proves the graph can't run away —" (point) "—
> a cyclic graph hits the hard step cap and aborts instead of looping forever."

## 4:00–4:40 — Safety & audit

```powershell
Get-Content logs\sample_agent_messages.jsonl | Select-Object -First 3
```

> "Every agent-to-agent message is logged with a timestamp and token cost. Every
> finding traces to an `exec_id` in the execution audit. Agents reach evidence
> only through a read-only harness — no shell, no write, no network — so even if
> the agents *colluded* on a wrong theory, they still can't alter evidence or cite
> a tool run that never happened."

## 4:40–5:00 — Close

> "Inquest: a multi-agent DFIR tribunal where accuracy comes from agents
> *disagreeing* — cross-examined, corroborated across disk, memory and logs, and
> sent back for more when the judge isn't satisfied. Reproducible, audited, and it
> runs in under a minute with zero dependencies."

---

### One-take fallback (single command)

```powershell
$env:PYTHONPATH = "src"; python -m inquest.cli investigate; python -m inquest.benchmark; python -m pytest -q
```
