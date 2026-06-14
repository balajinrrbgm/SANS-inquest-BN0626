"""Optional MCP server wrapper around the tribunal.

This is a thin adapter: it exposes the same adversarial tribunal as Model
Context Protocol tools so an MCP-capable client (Claude Desktop, an IDE agent,
etc.) can drive an investigation and read the agent-to-agent transcript. It is
intentionally optional — the core library and CLI have no MCP dependency. Import
this module only when the ``mcp`` extra is installed (``pip install
inquest-dfir[mcp]``).

Run with::

    inquest serve --case-dir fixtures/case_hrws09
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from inquest.tribunal import Tribunal

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASE = REPO_ROOT / "fixtures" / "case_hrws09"


def _result_payload(case_dir: Path, adversarial: bool, max_iterations: int) -> dict[str, Any]:
    result = Tribunal(Path(case_dir)).run(
        adversarial=adversarial, max_iterations=max_iterations
    )
    return {
        "case": result.case_id,
        "mode": "adversarial" if result.adversarial else "naive",
        "iterations": result.iterations,
        "tool_runs": result.tool_runs,
        "tokens": result.total_tokens,
        "graph_path": result.graph_path,
        "findings": result.findings,
        "struck": result.struck,
        "transcript": result.transcript,
    }


def build_server(case_dir: Path = DEFAULT_CASE):
    """Construct the FastMCP server. Requires the ``mcp`` extra."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:  # pragma: no cover - exercised only without extra
        raise SystemExit(
            "The 'mcp' extra is required to serve. Install with: "
            "pip install inquest-dfir[mcp]"
        ) from exc

    case_dir = Path(case_dir)
    mcp = FastMCP("inquest")

    @mcp.tool()
    def run_investigation(adversarial: bool = True, max_iterations: int = 3) -> dict[str, Any]:
        """Run the adversarial multi-agent tribunal over the loaded case.

        Returns confidence-rated, evidence-cited findings, the claims struck on
        cross-examination, and the full agent-to-agent debate transcript.
        """
        return _result_payload(case_dir, adversarial, max_iterations)

    @mcp.tool()
    def list_findings() -> list[dict[str, Any]]:
        """Return only the surviving findings (no transcript) for the case."""
        return _result_payload(case_dir, True, 3)["findings"]

    @mcp.tool()
    def get_transcript() -> list[dict[str, Any]]:
        """Return the agent-to-agent message bus transcript for the case."""
        return _result_payload(case_dir, True, 3)["transcript"]

    return mcp


def serve(case_dir: Path = DEFAULT_CASE) -> None:
    """Start the MCP server over stdio (blocking)."""
    build_server(case_dir).run()


if __name__ == "__main__":  # pragma: no cover
    serve()
