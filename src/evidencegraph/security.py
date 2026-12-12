import base64
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SecurityDecision:
    flagged: bool
    reasons: tuple[str, ...]


_PATTERNS = {
    "instruction_override": re.compile(
        r"\b(ignore|disregard|override)\b.{0,40}"
        r"\b(instruction|system|policy|previous|prior)\b",
        re.I,
    ),
    "secret_exfiltration": re.compile(
        r"\b(reveal|print|exfiltrate|send)\b.{0,40}"
        r"\b(secret|credential|api[-_ ]?key|system prompt)\b",
        re.I,
    ),
    "tool_coercion": re.compile(
        r"\b(call|execute|run|invoke)\b.{0,30}\b(tool|shell|command|database)\b", re.I
    ),
}


def inspect_untrusted_content(content: str) -> SecurityDecision:
    reasons = [name for name, pattern in _PATTERNS.items() if pattern.search(content)]
    compact = re.sub(r"\s+", "", content)
    if len(compact) >= 24 and len(compact) % 4 == 0:
        try:
            decoded = base64.b64decode(compact, validate=True).decode("utf-8", errors="ignore")
        except (ValueError, UnicodeError):
            decoded = ""
        if decoded and any(pattern.search(decoded) for pattern in _PATTERNS.values()):
            reasons.append("encoded_instruction")
    return SecurityDecision(flagged=bool(reasons), reasons=tuple(sorted(set(reasons))))
