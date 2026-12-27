"""Human-in-the-Loop (HITL) confirmation hooks for high-stakes actions."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from tripcraft.observability.logger import get_logger

_LOGGER = get_logger("hitl_hook")

ConfirmationHandler = Callable[[str, dict[str, Any]], bool]


def cli_confirmation_prompt(action_name: str, details: dict[str, Any]) -> bool:
    """Interactive terminal prompt requiring explicit human approval before execution."""
    if os.getenv("TRIPCRAFT_AUTO_APPROVE", "false").lower() == "true":
        _LOGGER.info("hitl_auto_approved_for_demo", action=action_name)
        return True

    print(f"\n[HUMAN CONFIRMATION REQUIRED] Action: {action_name}")
    for key, value in details.items():
        print(f"  - {key}: {value}")
    answer = input("Approve execution? [y/N]: ").strip().lower()
    approved = answer in {"y", "yes"}
    _LOGGER.info("hitl_decision", action=action_name, approved=approved)
    return approved


class HumanInTheLoopGate:
    """Gate that pauses high-stakes tool calls until a human confirms."""

    def __init__(self, handler: ConfirmationHandler | None = None) -> None:
        self._handler = handler or cli_confirmation_prompt

    def set_handler(self, handler: ConfirmationHandler) -> None:
        """Override confirmation handler (useful for UI adapters or automated tests)."""
        self._handler = handler

    def require_confirmation(self, action_name: str, details: dict[str, Any]) -> bool:
        """Request explicit human confirmation and log the decision."""
        _LOGGER.info("hitl_gate_triggered", action=action_name, details=details)
        return self._handler(action_name, details)


# Shared default gate instance used by high-stakes booking/expense tools
DEFAULT_HITL_GATE = HumanInTheLoopGate()
