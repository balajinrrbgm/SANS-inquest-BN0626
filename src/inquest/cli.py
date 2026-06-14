"""Command-line entry point: ``inquest <command>``.

* ``investigate`` — run the adversarial tribunal and print the findings + the
  agent debate transcript.
* ``benchmark``   — naive vs tribunal accuracy comparison.
* ``serve``       — expose the tribunal as an MCP server (requires the ``mcp`` extra).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from inquest.benchmark import format_report, run_benchmark
from inquest.tribunal import Tribunal

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASE = REPO_ROOT / "fixtures" / "case_hrws09"


def _cmd_investigate(args: argparse.Namespace) -> int:
    case_dir = Path(args.case_dir)
    audit_path = case_dir / "analysis" / "exec_audit.jsonl" if args.write_logs else None
    bus_path = case_dir / "analysis" / "agent_messages.jsonl" if args.write_logs else None
    trib = Tribunal(case_dir, audit_path=audit_path, bus_path=bus_path)
    result = trib.run(adversarial=not args.naive, max_iterations=args.max_iterations)

    if args.json:
        print(json.dumps({
            "case": result.case_id,
            "iterations": result.iterations,
            "findings": result.findings,
            "struck": result.struck,
            "transcript": result.transcript,
            "graph_path": result.graph_path,
        }, indent=2))
        return 0

    mode = "naive single pass" if args.naive else "adversarial tribunal"
    print(f"=== Inquest — {result.case_id} ({mode}) ===")
    print(f"tool runs: {result.tool_runs}   iterations: {result.iterations}   "
          f"messages: {len(result.transcript)}   tokens: {result.total_tokens}")
    print(f"graph: {' → '.join(result.graph_path)}\n")

    print("FINDINGS")
    for f in result.findings:
        print(f"  [{f['confidence']}] {f['claim_id']}  {f['title']}")
        print(f"      MITRE: {', '.join(f['mitre']) or '-'}   sources: {', '.join(f['sources']) or '-'}")
        print(f"      evidence: {', '.join(r['exec_id'] for r in f['evidence_refs'])}")
        for o in f["objections"]:
            print(f"      objection ({o['kind']}): {o['reason']}")
    if result.struck:
        print("\nSTRUCK ON CROSS-EXAMINATION")
        for f in result.struck:
            reason = f["rulings"][-1] if f["rulings"] else (
                f["objections"][-1]["reason"] if f["objections"] else "")
            print(f"  [STRUCK] {f['claim_id']}  {f['title']}")
            print(f"      {reason}")

    print("\nDEBATE TRANSCRIPT (agent → agent)")
    for m in result.transcript:
        print(f"  #{m['seq']:02d} {m['sender']} → {m['recipient']} [{m['kind']}]: {m['summary']}")
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    report = run_benchmark(Path(args.case_dir))
    print(json.dumps(report, indent=2) if args.json else format_report(report))
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    from inquest.server import serve

    serve(case_dir=Path(args.case_dir))
    return 0


def _force_utf8_stdout() -> None:
    """Avoid UnicodeEncodeError when piping non-ASCII output on Windows (cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):  # pragma: no cover - defensive
                pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_stdout()
    p = argparse.ArgumentParser(prog="inquest", description="Adversarial multi-agent DFIR tribunal.")
    sub = p.add_subparsers(dest="command", required=True)

    i = sub.add_parser("investigate", help="Run the tribunal and print findings + transcript.")
    i.add_argument("--case-dir", default=str(DEFAULT_CASE))
    i.add_argument("--naive", action="store_true", help="Disable adversarial review (baseline).")
    i.add_argument("--max-iterations", type=int, default=3)
    i.add_argument("--write-logs", action="store_true", help="Persist audit + message logs.")
    i.add_argument("--json", action="store_true")
    i.set_defaults(func=_cmd_investigate)

    b = sub.add_parser("benchmark", help="Naive vs tribunal accuracy comparison.")
    b.add_argument("--case-dir", default=str(DEFAULT_CASE))
    b.add_argument("--json", action="store_true")
    b.set_defaults(func=_cmd_benchmark)

    s = sub.add_parser("serve", help="Expose the tribunal as an MCP server (needs the 'mcp' extra).")
    s.add_argument("--case-dir", default=str(DEFAULT_CASE))
    s.set_defaults(func=_cmd_serve)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
