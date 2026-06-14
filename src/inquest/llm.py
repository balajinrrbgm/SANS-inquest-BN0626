"""Optional LLM backend.

The tribunal's *decisions* are deterministic, rule-based logic (so the whole
system is reproducible offline and unit-testable). The LLM, when configured, is
used only to phrase an agent's reasoning narration for the human-readable
transcript — never to decide whether a claim stands. This keeps the headline
safety and accuracy properties independent of any particular model.

Provide your own client by implementing :class:`Reasoner`; the default
:class:`DeterministicReasoner` simply returns the structured narration the agent
already produced, with a token estimate, so logs have an identical shape with or
without a live model.
"""

from __future__ import annotations

from typing import Protocol

from inquest.bus import estimate_tokens


class Reasoner(Protocol):
    def narrate(self, role: str, prompt: str) -> tuple[str, int, int]:
        """Return (text, tokens_in, tokens_out)."""
        ...


class DeterministicReasoner:
    """Default: pass the agent's structured narration through unchanged."""

    def narrate(self, role: str, prompt: str) -> tuple[str, int, int]:
        return prompt, estimate_tokens(role + prompt), estimate_tokens(prompt)
