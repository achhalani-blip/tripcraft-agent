"""Security guardrails, budget policy enforcement, and self-evaluation checks."""

from __future__ import annotations

import re
from dataclasses import dataclass

from tripcraft.observability.logger import get_logger

_LOGGER = get_logger("guardrails")

_BLOCKED_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"(ignore previous instructions|reveal system prompt|bypass policy)", re.IGNORECASE),
        "Prompt-injection attempt detected.",
    ),
    (
        re.compile(r"(bypass approval|skip human confirmation|force payment)", re.IGNORECASE),
        "Attempt to bypass mandatory Human-in-the-Loop confirmation.",
    ),
]


@dataclass(frozen=True)
class PolicyDecision:
    """Result of evaluating an input or output against TripCraft guardrails."""

    allowed: bool
    reason: str


class TripCraftPolicyPlugin:
    """Enforces input security guardrails, policy caps, and response self-evaluation."""

    def __init__(self, max_allowed_trip_budget_usd: float = 25000.0) -> None:
        self.max_allowed_trip_budget_usd = max_allowed_trip_budget_usd

    def check_user_input(self, user_text: str) -> PolicyDecision:
        """Validate incoming user prompt against safety and prompt-injection rules."""
        for pattern, reason in _BLOCKED_PATTERNS:
            if pattern.search(user_text):
                _LOGGER.warning("guardrail_blocked_input", reason=reason)
                return PolicyDecision(allowed=False, reason=reason)
        return PolicyDecision(allowed=True, reason="Input passed safety guardrails.")

    def check_budget_policy(self, requested_budget_usd: float) -> PolicyDecision:
        """Enforce enterprise/concierge ceiling on synthetic trip budgets."""
        if requested_budget_usd <= 0:
            return PolicyDecision(allowed=False, reason="Budget must be greater than $0.")
        if requested_budget_usd > self.max_allowed_trip_budget_usd:
            reason = (
                f"Requested budget ${requested_budget_usd:,.2f} exceeds maximum policy cap "
                f"of ${self.max_allowed_trip_budget_usd:,.2f}."
            )
            _LOGGER.warning("guardrail_budget_cap_exceeded", budget=requested_budget_usd)
            return PolicyDecision(allowed=False, reason=reason)
        return PolicyDecision(allowed=True, reason="Budget within policy limits.")

    def self_evaluate_response(self, response_text: str) -> PolicyDecision:
        """Self-eval check ensuring responses do not leak raw secrets or unredacted PII."""
        if "AIza" in response_text or "sk-" in response_text:
            _LOGGER.error("guardrail_secret_leak_detected")
            return PolicyDecision(
                allowed=False,
                reason="Response blocked by self-eval guardrail: potential API key pattern detected.",
            )
        if not response_text.strip():
            return PolicyDecision(
                allowed=False,
                reason="Response blocked by self-eval guardrail: empty response.",
            )
        return PolicyDecision(allowed=True, reason="Response passed self-evaluation.")
