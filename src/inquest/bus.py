"""The message bus — every agent-to-agent communication flows through here.

For a multi-agent submission, the bus *is* the audit trail: it records who said
what to whom, when, about which claim, and how many tokens it cost. Single-agent
designs hide this inside one context window; decomposing the work makes the
reasoning legible and replayable.

Token accounting is real when a live LLM is used; in the default deterministic
mode it is estimated from message size (~4 chars/token) so the logs have the
same shape and judges can reason about cost.
"""

from __future__ import annotations

import json
from pathlib import Path

from inquest.state import Message, utcnow_iso


def estimate_tokens(text: str) -> int:
    return max(1, len(text or "") // 4)


class MessageBus:
    """Ordered, timestamped, token-accounted message log."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else None
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # start fresh each run so the committed sample is deterministic
            self.path.write_text("", encoding="utf-8")
        self._seq = 0
        self.messages: list[Message] = []
        self.tokens_in = 0
        self.tokens_out = 0

    def post(
        self,
        *,
        sender: str,
        recipient: str,
        kind: str,
        subject: str,
        summary: str,
        refs: list[str] | None = None,
        tokens_in: int | None = None,
        tokens_out: int | None = None,
    ) -> Message:
        self._seq += 1
        ti = tokens_in if tokens_in is not None else estimate_tokens(subject)
        to = tokens_out if tokens_out is not None else estimate_tokens(summary)
        msg = Message(
            seq=self._seq,
            ts=utcnow_iso(),
            sender=sender,
            recipient=recipient,
            kind=kind,
            subject=subject,
            summary=summary,
            refs=list(refs or []),
            tokens_in=ti,
            tokens_out=to,
        )
        self.tokens_in += ti
        self.tokens_out += to
        self.messages.append(msg)
        if self.path:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(msg.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")
        return msg

    @property
    def total_tokens(self) -> int:
        return self.tokens_in + self.tokens_out

    def transcript(self) -> list[dict]:
        return [m.to_dict() for m in self.messages]
