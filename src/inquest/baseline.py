"""Known-good / known-bad baseline used by the Skeptic to challenge claims.

A senior analyst does not flag every binary whose name looks scary, nor accept
every confident assertion. The Skeptic uses this small, offline, auditable
baseline to strike two classes of error: benign binaries flagged by name
(false positives) and offensive tooling that must always be treated as hostile.
In production this would be backed by the NSRL or an org-wide gold image.
"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass


@dataclass(frozen=True)
class Verdict:
    verdict: str  # "known_good" | "known_bad" | "unknown"
    reason: str


# SHA-1 -> (canonical name, note). Illustrative digests for the bundled case.
KNOWN_GOOD_SHA1 = {
    "3f3b1a2c4d5e6f70819a2b3c4d5e6f7081920304": (
        "svchost.exe",
        "Microsoft Windows service host — signed, expected in System32.",
    ),
    "b1946ac92492d2347c6235b4d2611184c4f1e2a3": (
        "MsMpEng.exe",
        "Microsoft Defender antimalware service executable.",
    ),
}

KNOWN_GOOD_PATHS = {
    r"c:\windows\system32\svchost.exe",
    r"c:\windows\system32\*\msmpeng.exe",
}

KNOWN_BAD_NAMES = {"mimikatz.exe", "m.exe", "lazagne.exe", "procdump64.exe", "rubeus.exe"}


def _path_matches(path: str, patterns: set[str]) -> bool:
    p = (path or "").lower().replace("/", "\\")
    return any(fnmatch.fnmatch(p, pat) for pat in patterns)


class Baseline:
    def classify(self, *, name: str = "", path: str = "", sha1: str = "") -> Verdict:
        sha1 = (sha1 or "").lower()
        name_l = (name or "").lower()
        if name_l in KNOWN_BAD_NAMES:
            return Verdict("known_bad", f"{name} matches a known offensive-tool name")
        if sha1 and sha1 in KNOWN_GOOD_SHA1:
            canon, note = KNOWN_GOOD_SHA1[sha1]
            return Verdict("known_good", f"SHA-1 matches {canon}: {note}")
        if path and _path_matches(path, KNOWN_GOOD_PATHS):
            return Verdict("known_good", f"path {path} matches a known-good install location")
        return Verdict("unknown", "not present in baseline")
