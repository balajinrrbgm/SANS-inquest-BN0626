# Dataset — the synthetic HRWS09 case

> **Everything in `fixtures/case_hrws09/` is synthetic.** It was authored by hand
> for this submission. No real host, user, malware sample, network endpoint, or
> hash is represented. The C2 IP and all SHA-1 values are fabricated placeholders.
> See [sim/manifest.json](../fixtures/case_hrws09/sim/manifest.json).

## Why synthetic

Real intrusion images can't be redistributed (PII, malware, licensing), and they
aren't reproducible — numbers would drift run to run. A small, internally
consistent synthetic case lets *anyone* re-run the benchmark offline and get the
**exact** numbers in [ACCURACY_REPORT.md](ACCURACY_REPORT.md), while still
exercising the senior-vs-junior judgement the hackathon is about.

## The scenario

Workstation **HRWS09** (Windows 10, user `jdoe`, `10.0.0.37`), incident window
2026-06-01 ~09:11–09:45. A phishing document kicks off a textbook intrusion:

1. **Initial access** — `Statement_Q2.docm` macro spawns PowerShell with an
   encoded command (`IA_PHISHING_MACRO`).
2. **Dropper** — PowerShell drops a masquerading implant to
   `C:\ProgramData\svch0st.exe` (note the zero) — `BEACON_DROP`.
3. **C2** — the implant holds an ESTABLISHED connection to `91.219.236.18:8443`
   (`C2_BEACON`).
4. **Fileless injection** — it reflectively injects into `rundll32.exe`, leaving
   an RWX region in memory with **no backing module on disk** (`FILELESS_INJECTION`).
5. **Persistence** — a scheduled task `WindowsHealthService` re-launches it
   (`PERSISTENCE_SCHEDULED_TASK`).
6. **Credential theft** — a dumping tool `m.exe` is executed (`CREDENTIAL_THEFT`).
7. **Anti-forensics** — the dropper's `$SI` creation time is backdated to 2020
   while `$FN` shows 2026 (`TIMESTOMP`).

Two deliberate traps for an over-eager analyst:

* A **legitimate** `C:\Windows\System32\svchost.exe` (known-good SHA-1) — present
  to bait name-only flagging into a false positive.
* The exfil **volume** is unknowable from the captured artifacts — present to bait
  a confident, unsupported "~2 GB exfiltrated" claim.

## The artifacts (`fixtures/case_hrws09/sim/`)

Each file is simulated output of a standard read-only SIFT tool. Column headers
match the real tools so the parsers are realistic.

| File | Simulates | Family | Drives |
| --- | --- | --- | --- |
| [mft.csv](../fixtures/case_hrws09/sim/mft.csv) | MFTECmd ($MFT) | disk | dropper presence; `$SI`/`$FN` timestomp |
| [amcache.csv](../fixtures/case_hrws09/sim/amcache.csv) | AmcacheParser | disk | execution + SHA-1 (good vs bad) |
| [prefetch.csv](../fixtures/case_hrws09/sim/prefetch.csv) | PECmd | disk | execution corroboration |
| [evtx_security.csv](../fixtures/case_hrws09/sim/evtx_security.csv) | EvtxECmd (Security) | log | macro→PowerShell, scheduled task, `m.exe` |
| [vol_pslist.txt](../fixtures/case_hrws09/sim/vol_pslist.txt) | Volatility `windows.pslist` | memory | process tree (svch0st→rundll32) |
| [vol_netscan.txt](../fixtures/case_hrws09/sim/vol_netscan.txt) | Volatility `windows.netscan` | memory | the C2 connection (no byte/volume columns — by design) |
| [vol_malfind.txt](../fixtures/case_hrws09/sim/vol_malfind.txt) | Volatility `windows.malfind` | memory | the RWX injected region |

## Ground truth

[fixtures/ground_truth/case_hrws09.json](../fixtures/ground_truth/case_hrws09.json)
lists the 7 true findings (each with a stable `key`, title, family and MITRE
techniques) and a `benign_must_not_flag` entry for the legitimate `svchost.exe`.
The benchmark scores agent output against this file; the agents tag each emitted
claim with the matching `gt:<KEY>` so scoring is unambiguous.

## How the case maps to MITRE ATT&CK

| Finding | Technique(s) |
| --- | --- |
| Initial access via macro | T1566.001, T1059.001 |
| Dropper in `C:\ProgramData` | T1105, T1059 |
| C2 channel | T1071.001 |
| Fileless injection | T1055 |
| Scheduled-task persistence | T1053.005 |
| Credential dumping | T1003.001 |
| Timestomping | T1070.006 |

## Extending it

Add a sibling directory `fixtures/case_<name>/sim/` with the same artifact files,
write `fixtures/ground_truth/case_<name>.json`, and run
`python -m inquest.benchmark --case-dir fixtures/case_<name>`. The agents,
parsers and scoring are case-agnostic.
