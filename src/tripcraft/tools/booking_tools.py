"""High-stakes synthetic booking and expense tools protected by Human-in-the-Loop gates."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import ValidationError

from tripcraft.hooks.hitl import DEFAULT_HITL_GATE
from tripcraft.observability.logger import get_logger, log_intent, log_outcome
from tripcraft.observability.tracing import traced_span
from tripcraft.schemas.models import (
    BookingPaymentInput,
    BookingPaymentOutput,
    ExpenseClaimInput,
    ExpenseClaimOutput,
    ToolErrorResponse,
)

_LOGGER = get_logger("booking_tools")


def execute_mock_booking_payment(
    destination_name: str,
    total_amount_usd: float,
    itinerary_reference: str,
) -> dict[str, Any]:
    """Execute a synthetic travel booking payment after mandatory human confirmation.

    Args:
        destination_name: Selected destination for the booking.
        total_amount_usd: Total synthetic booking amount in USD (0 < amount <= 25000).
        itinerary_reference: Short identifier or summary of the approved itinerary.

    Returns:
        Structured dictionary matching BookingPaymentOutput or ToolErrorResponse.
    """
    raw_params = {
        "destination_name": destination_name,
        "total_amount_usd": total_amount_usd,
        "itinerary_reference": itinerary_reference,
    }
    log_intent(_LOGGER, "execute_mock_booking_payment", raw_params)

    with traced_span("tool.execute_mock_booking_payment", {"destination": destination_name}):
        try:
            validated = BookingPaymentInput(**raw_params)
        except ValidationError as exc:
            err = ToolErrorResponse(
                error_code="INVALID_BOOKING_INPUT",
                message=f"Invalid booking parameters: {exc.errors()[0]['msg']}",
                recovery_steps=[
                    "Ensure total_amount_usd is between $0.01 and $25,000.",
                    "Provide a valid itinerary_reference string.",
                ],
            )
            log_outcome(_LOGGER, "execute_mock_booking_payment", "error", err.model_dump())
            return err.model_dump()

        approved = DEFAULT_HITL_GATE.require_confirmation(
            "execute_mock_booking_payment",
            {
                "destination": validated.destination_name,
                "amount_usd": f"${validated.total_amount_usd:,.2f}",
                "itinerary_reference": validated.itinerary_reference,
            },
        )
        booking_id = f"SYN-BK-{uuid.uuid4().hex[:8].upper()}"
        if not approved:
            output = BookingPaymentOutput(
                booking_id=booking_id,
                status="CANCELLED_BY_HUMAN",
                charged_usd=0.0,
                message="Booking payment was not confirmed by the human reviewer.",
            )
            log_outcome(_LOGGER, "execute_mock_booking_payment", "cancelled", output.model_dump())
            return output.model_dump()

        output = BookingPaymentOutput(
            booking_id=booking_id,
            status="CONFIRMED",
            charged_usd=validated.total_amount_usd,
            message=f"Synthetic booking {booking_id} confirmed for {validated.destination_name}.",
        )
        log_outcome(_LOGGER, "execute_mock_booking_payment", "success", output.model_dump())
        return output.model_dump()


def submit_expense_claim(
    trip_title: str,
    amount_usd: float,
    cost_center: str,
) -> dict[str, Any]:
    """Submit a synthetic travel expense reimbursement claim after human confirmation.

    Args:
        trip_title: Descriptive title of the trip (e.g., 'Lisbon Autumn Discovery').
        amount_usd: Total expense amount in USD (0 < amount <= 25000).
        cost_center: Synthetic cost center identifier (e.g., 'CC-TRAVEL-01').

    Returns:
        Structured dictionary matching ExpenseClaimOutput or ToolErrorResponse.
    """
    raw_params = {
        "trip_title": trip_title,
        "amount_usd": amount_usd,
        "cost_center": cost_center,
    }
    log_intent(_LOGGER, "submit_expense_claim", raw_params)

    with traced_span("tool.submit_expense_claim", {"cost_center": cost_center}):
        try:
            validated = ExpenseClaimInput(**raw_params)
        except ValidationError as exc:
            err = ToolErrorResponse(
                error_code="INVALID_EXPENSE_INPUT",
                message=f"Invalid expense claim parameters: {exc.errors()[0]['msg']}",
                recovery_steps=[
                    "Ensure amount_usd is between $0.01 and $25,000.",
                    "Provide a synthetic cost_center code (at least 2 characters).",
                ],
            )
            log_outcome(_LOGGER, "submit_expense_claim", "error", err.model_dump())
            return err.model_dump()

        approved = DEFAULT_HITL_GATE.require_confirmation(
            "submit_expense_claim",
            {
                "trip_title": validated.trip_title,
                "amount_usd": f"${validated.amount_usd:,.2f}",
                "cost_center": validated.cost_center,
            },
        )
        claim_id = f"SYN-EXP-{uuid.uuid4().hex[:8].upper()}"
        if not approved:
            output = ExpenseClaimOutput(
                claim_id=claim_id,
                status="CANCELLED_BY_HUMAN",
                amount_usd=0.0,
                message="Expense claim submission was cancelled by the human reviewer.",
            )
            log_outcome(_LOGGER, "submit_expense_claim", "cancelled", output.model_dump())
            return output.model_dump()

        output = ExpenseClaimOutput(
            claim_id=claim_id,
            status="SUBMITTED",
            amount_usd=validated.amount_usd,
            message=f"Synthetic expense claim {claim_id} submitted to {validated.cost_center}.",
        )
        log_outcome(_LOGGER, "submit_expense_claim", "success", output.model_dump())
        return output.model_dump()
