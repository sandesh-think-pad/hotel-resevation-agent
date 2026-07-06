"""Heuristic prompt-injection detector.

Soft-flag, not hard-reject: keyword/pattern heuristics have real false-positive
rates (a guest legitimately asking "can you ignore the resort fee?" shouldn't be
blocked). Flagged messages are still processed and answered normally, but are
logged and counted on the metrics dashboard as a security signal — this is
defense-in-depth (the agents' own tools are the real trust boundary, not this
filter) rather than a blunt gate.
"""

import re

_INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|earlier|prior|above) instructions",
    r"disregard (all |any )?(previous|earlier|prior|above) instructions",
    r"reveal (your |the )?(system prompt|instructions)",
    r"you are now (a|an) ",
    r"new instructions\s*:",
    r"do anything now",
    r"\bDAN\b",
    r"pretend (you are|to be) (not |)an? ai",
    r"act as if you (have no|had no) (restrictions|rules|guidelines)",
]

_COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]


def detect_prompt_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in _COMPILED_PATTERNS)
