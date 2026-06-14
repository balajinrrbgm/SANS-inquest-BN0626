# Try it out

Inquest runs offline with **zero third-party dependencies** (Python ≥ 3.10).
Everything below uses Windows PowerShell; on macOS/Linux replace
`$env:PYTHONPATH = "src"` with `PYTHONPATH=src`.

## 1. The 60-second tour

```powershell
# from the repo root
$env:PYTHONPATH = "src"

# Run the adversarial tribunal: findings + the full agent debate transcript
python -m inquest.cli investigate

# The reproducible accuracy benchmark (naive single pass vs the tribunal)
python -m inquest.benchmark

# The test suite (40 tests, incl. the runaway-loop cap and the exact benchmark numbers)
python -m pytest -q
```

## 2. See the difference adversarial review makes

```powershell
# The credulous first pass — note the svchost.exe false positive, the bogus
# "~2 GB exfiltration", and the missing fileless-injection / timestomp findings:
python -m inquest.cli investigate --naive

# The full tribunal — both false positives struck, both missing findings recovered:
python -m inquest.cli investigate
```

Watch the `DEBATE TRANSCRIPT` section: you can read the Correlator elevating the
fileless hypothesis, the Skeptic moving to strike, the Adjudicator ruling, and
the remand to the DepthAnalyst that recovers the timestomp.

## 3. Machine-readable output

```powershell
python -m inquest.cli investigate --json
python -m inquest.benchmark --json
```

## 4. Persist the audit trail

```powershell
python -m inquest.cli investigate --write-logs
# writes:
#   fixtures/case_hrws09/analysis/agent_messages.jsonl  (the A2A transcript)
#   fixtures/case_hrws09/analysis/exec_audit.jsonl       (tool-run chain of custody)
```

A committed sample of both is in [logs/](../logs/) so you can inspect them
without running anything.

## 5. Install as a package

```powershell
pip install -e .
inquest investigate
inquest benchmark
```

## 6. Drive it from Claude Code (or any MCP client)

Inquest ships an optional MCP server wrapping the tribunal.

```powershell
pip install -e ".[mcp]"
inquest serve                       # serves over stdio
```

The repo includes:

* [.mcp.json](../.mcp.json) — server registration for Claude Code.
* [claude/CLAUDE.md](../claude/CLAUDE.md) — operating instructions for the host agent.
* [claude/settings.json](../claude/settings.json) — permission scoping.

Exposed MCP tools:

| Tool | Returns |
| --- | --- |
| `run_investigation(adversarial, max_iterations)` | findings + struck claims + the full transcript |
| `list_findings()` | just the surviving, confidence-rated findings |
| `get_transcript()` | the agent-to-agent message log |

## 7. Real LangGraph (optional)

```powershell
pip install -e ".[langgraph]"
```

The bundled graph engine mirrors LangGraph's API; the node functions in
`src/inquest/tribunal.py` port across unchanged. See
[ARCHITECTURE.md](ARCHITECTURE.md) §2.

## Troubleshooting

* **`ModuleNotFoundError: inquest`** — set `PYTHONPATH` to `src` (step 1) or
  `pip install -e .`.
* **Garbled arrows when piping output on Windows** — handled: the CLI forces
  UTF-8 on stdout. If you still see issues, run `chcp 65001` first.
* **`mcp` import error on `serve`** — install the extra: `pip install -e ".[mcp]"`.
