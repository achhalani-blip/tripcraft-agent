"""Structured JSON logging with PII redaction and Intent vs. Outcome capture."""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog

from tripcraft.observability.pii import redact_pii_payload


def _redact_event_dict(_: Any, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Structlog processor that scrubs PII from all logged fields."""
    return redact_pii_payload(event_dict)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure structlog for machine-readable JSON output."""
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.add_log_level,
            _redact_event_dict,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "tripcraft") -> structlog.BoundLogger:
    """Return a bound structured logger."""
    return structlog.get_logger(component=name)


def log_intent(logger: structlog.BoundLogger, action: str, intended_params: dict[str, Any]) -> None:
    """Record the agent's intended action and parameters BEFORE execution."""
    logger.info(
        "agent_action_intent",
        phase="intent",
        action=action,
        intended_params=redact_pii_payload(intended_params),
    )


def log_outcome(
    logger: structlog.BoundLogger,
    action: str,
    status: str,
    outcome_summary: dict[str, Any],
) -> None:
    """Record the actual execution outcome AFTER tool or agent execution."""
    logger.info(
        "agent_action_outcome",
        phase="outcome",
        action=action,
        status=status,
        outcome_summary=redact_pii_payload(outcome_summary),
    )
