"""Frozen, label-free acceptance policy for generated financial programs."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

_OPERATION = re.compile(r"(?:^|,\s*)([a-z_]+)\(")


@dataclass(frozen=True)
class AdapterAcceptancePolicy:
    confidence_threshold: float = -0.0083
    max_steps: int = 1
    max_generated_tokens: int = 25

    def as_dict(self) -> dict[str, float | int]:
        return asdict(self)


FROZEN_ADAPTER_POLICY = AdapterAcceptancePolicy()


def generated_program_steps(program: object) -> int:
    return len(_OPERATION.findall(str(program or "")))


def accept_generated_program(
    row: dict[str, object],
    policy: AdapterAcceptancePolicy = FROZEN_ADAPTER_POLICY,
) -> bool:
    """Return whether a generated row is safe enough to answer.

    Every input is available at inference time. Gold correctness, case IDs and
    dataset membership are intentionally absent from this decision.
    """

    confidence = row.get("mean_token_log_probability")
    return (
        row.get("error") is None
        and row.get("response_is_program_consistent") is True
        and confidence is not None
        and float(confidence) >= policy.confidence_threshold
        and generated_program_steps(row.get("program")) <= policy.max_steps
        and generated_program_steps(row.get("program")) >= 1
        and int(row.get("generated_tokens") or 0) <= policy.max_generated_tokens
    )
