"""Itinerary generation and budget compliance audit tools."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from tripcraft.observability.logger import get_logger, log_intent, log_outcome
from tripcraft.observability.tracing import traced_span
from tripcraft.schemas.models import (
    AuditBudgetInput,
    AuditBudgetOutput,
    BuildItineraryInput,
    BuildItineraryOutput,
    ItineraryDay,
    ToolErrorResponse,
)

_LOGGER = get_logger("planning_tools")

_DESTINATION_BASE_DAILY_COST: dict[str, float] = {
    "lisbon": 210.0,
    "kyoto": 240.0,
    "banff": 260.0,
    "oaxaca": 155.0,
    "reykjavik": 320.0,
    "dubrovnik": 225.0,
}


def build_day_by_day_itinerary(
    destination_name: str,
    duration_days: int,
    interests: list[str] | None = None,
) -> dict[str, Any]:
    """Build a structured day-by-day synthetic travel itinerary for a selected destination.

    Args:
        destination_name: Selected destination name (e.g., 'Lisbon', 'Kyoto').
        duration_days: Number of days for the trip (1 to 14).
        interests: Optional list of traveler interests such as 'museums' or 'hiking'.

    Returns:
        Structured dictionary matching BuildItineraryOutput or ToolErrorResponse.
    """
    raw_params = {
        "destination_name": destination_name,
        "duration_days": duration_days,
        "interests": interests or [],
    }
    log_intent(_LOGGER, "build_day_by_day_itinerary", raw_params)

    with traced_span("tool.build_day_by_day_itinerary", {"destination": destination_name}):
        try:
            validated = BuildItineraryInput(**raw_params)
        except ValidationError as exc:
            err = ToolErrorResponse(
                error_code="INVALID_ITINERARY_INPUT",
                message=f"Invalid itinerary parameters: {exc.errors()[0]['msg']}",
                recovery_steps=[
                    "Ensure duration_days is between 1 and 14.",
                    "Provide a valid destination_name.",
                ],
            )
            log_outcome(_LOGGER, "build_day_by_day_itinerary", "error", err.model_dump())
            return err.model_dump()

        daily_cost = _DESTINATION_BASE_DAILY_COST.get(validated.destination_name.lower(), 220.0)
        focus = ", ".join(validated.interests) if validated.interests else "local highlights"

        days = [
            ItineraryDay(
                day=idx,
                morning=f"Explore {validated.destination_name} neighborhood walk focused on {focus}.",
                afternoon=f"Guided synthetic cultural & culinary experience in {validated.destination_name}.",
                evening=f"Dinner at a local bistro in {validated.destination_name}.",
                estimated_day_cost_usd=daily_cost,
            )
            for idx in range(1, validated.duration_days + 1)
        ]

        lodging_and_activities = round(daily_cost * validated.duration_days, 2)
        transport = 550.0
        output = BuildItineraryOutput(
            destination_name=validated.destination_name,
            days=days,
            estimated_lodging_and_activities_usd=lodging_and_activities,
            estimated_transport_usd=transport,
        )
        log_outcome(
            _LOGGER,
            "build_day_by_day_itinerary",
            "success",
            {
                "destination": output.destination_name,
                "days": len(output.days),
                "total_est": lodging_and_activities + transport,
            },
        )
        return output.model_dump()


def audit_trip_budget_compliance(
    destination_name: str,
    duration_days: int,
    lodging_and_activities_usd: float,
    transport_usd: float,
    budget_cap_usd: float,
) -> dict[str, Any]:
    """Audit estimated trip costs against the traveler's budget cap and expense policy.

    Args:
        destination_name: Selected destination name.
        duration_days: Number of days in the itinerary.
        lodging_and_activities_usd: Total estimated lodging and daily activity spend in USD.
        transport_usd: Total estimated airfare and local transit spend in USD.
        budget_cap_usd: Maximum allowed trip budget in USD.

    Returns:
        Structured dictionary matching AuditBudgetOutput or ToolErrorResponse.
    """
    raw_params = {
        "destination_name": destination_name,
        "duration_days": duration_days,
        "lodging_and_activities_usd": lodging_and_activities_usd,
        "transport_usd": transport_usd,
        "budget_cap_usd": budget_cap_usd,
    }
    log_intent(_LOGGER, "audit_trip_budget_compliance", raw_params)

    with traced_span("tool.audit_trip_budget_compliance", {"destination": destination_name}):
        try:
            validated = AuditBudgetInput(**raw_params)
        except ValidationError as exc:
            err = ToolErrorResponse(
                error_code="INVALID_BUDGET_AUDIT_INPUT",
                message=f"Invalid budget audit parameters: {exc.errors()[0]['msg']}",
                recovery_steps=[
                    "Verify all cost fields are non-negative numbers.",
                    "Ensure budget_cap_usd is greater than 0.",
                ],
            )
            log_outcome(_LOGGER, "audit_trip_budget_compliance", "error", err.model_dump())
            return err.model_dump()

        total = round(validated.lodging_and_activities_usd + validated.transport_usd, 2)
        variance = round(validated.budget_cap_usd - total, 2)
        is_compliant = variance >= 0

        recommendations = (
            [f"Itinerary is within budget with ${variance:,.2f} buffer remaining."]
            if is_compliant
            else [
                f"Over budget by ${abs(variance):,.2f}.",
                "Reduce duration by 1 day or switch to a lower-cost destination such as Oaxaca or Lisbon.",
            ]
        )

        output = AuditBudgetOutput(
            total_estimated_usd=total,
            budget_cap_usd=validated.budget_cap_usd,
            is_compliant=is_compliant,
            variance_usd=variance,
            recommendations=recommendations,
        )
        log_outcome(_LOGGER, "audit_trip_budget_compliance", "success", output.model_dump())
        return output.model_dump()
