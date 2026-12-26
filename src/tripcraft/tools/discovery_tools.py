"""Destination discovery & selection tools with Pydantic schemas and guided error handling."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from tripcraft.observability.logger import get_logger, log_intent, log_outcome
from tripcraft.observability.tracing import traced_span
from tripcraft.schemas.models import (
    CandidateDestination,
    DiscoverDestinationsInput,
    DiscoverDestinationsOutput,
    ScoreDestinationFitInput,
    ScoreDestinationFitOutput,
    ToolErrorResponse,
)

_LOGGER = get_logger("discovery_tools")

# Strictly synthetic destination catalog for assessment demo purposes.
_SYNTHETIC_DESTINATIONS: list[CandidateDestination] = [
    CandidateDestination(
        name="Lisbon",
        country="Portugal",
        vibe_tags=["coastal", "cultural", "foodie", "historic"],
        best_seasons=["spring", "autumn"],
        estimated_daily_cost_usd=210.0,
        highlight="Tram rides, Atlantic viewpoints, and vibrant local markets.",
    ),
    CandidateDestination(
        name="Kyoto",
        country="Japan",
        vibe_tags=["cultural", "foodie", "historic", "nature"],
        best_seasons=["spring", "autumn"],
        estimated_daily_cost_usd=240.0,
        highlight="Temples, bamboo groves, and seasonal kaiseki dining.",
    ),
    CandidateDestination(
        name="Banff",
        country="Canada",
        vibe_tags=["mountain", "nature", "adventure"],
        best_seasons=["summer", "winter"],
        estimated_daily_cost_usd=260.0,
        highlight="Alpine lakes, glacier trails, and mountain hot springs.",
    ),
    CandidateDestination(
        name="Oaxaca",
        country="Mexico",
        vibe_tags=["foodie", "cultural", "historic"],
        best_seasons=["autumn", "winter", "spring"],
        estimated_daily_cost_usd=155.0,
        highlight="Artisan markets, culinary tours, and Monte Alban ruins.",
    ),
    CandidateDestination(
        name="Reykjavik",
        country="Iceland",
        vibe_tags=["nature", "adventure", "mountain"],
        best_seasons=["summer", "winter"],
        estimated_daily_cost_usd=320.0,
        highlight="Geothermal lagoons, waterfalls, and northern lights.",
    ),
    CandidateDestination(
        name="Dubrovnik",
        country="Croatia",
        vibe_tags=["coastal", "historic", "foodie"],
        best_seasons=["spring", "summer", "autumn"],
        estimated_daily_cost_usd=225.0,
        highlight="Adriatic sea kayaking and walled old-town walks.",
    ),
]


def discover_candidate_destinations(
    vibe: str,
    season: str,
    max_budget_usd: float,
    exclude_destinations: list[str] | None = None,
) -> dict[str, Any]:
    """Discover new synthetic travel destinations matching vibe, season, and budget.

    Args:
        vibe: Desired trip theme such as 'coastal', 'cultural', 'mountain', or 'foodie'.
        season: Target travel season ('spring', 'summer', 'autumn', or 'winter').
        max_budget_usd: Maximum total trip budget in USD (must be > 0 and <= 50000).
        exclude_destinations: Optional list of previously visited destinations to skip.

    Returns:
        Structured dictionary matching DiscoverDestinationsOutput or ToolErrorResponse.
    """
    raw_params = {
        "vibe": vibe,
        "season": season,
        "max_budget_usd": max_budget_usd,
        "exclude_destinations": exclude_destinations or [],
    }
    log_intent(_LOGGER, "discover_candidate_destinations", raw_params)

    with traced_span("tool.discover_candidate_destinations", {"vibe": vibe, "season": season}):
        try:
            validated = DiscoverDestinationsInput(**raw_params)
        except ValidationError as exc:
            err = ToolErrorResponse(
                error_code="INVALID_DISCOVERY_INPUT",
                message=f"Invalid destination search parameters: {exc.errors()[0]['msg']}",
                recovery_steps=[
                    "Ensure season is one of: spring, summer, autumn, winter.",
                    "Ensure max_budget_usd is between 1 and 50000.",
                    "Provide a descriptive vibe such as 'coastal' or 'cultural'.",
                ],
            )
            log_outcome(_LOGGER, "discover_candidate_destinations", "error", err.model_dump())
            return err.model_dump()

        excluded_lower = {d.strip().lower() for d in validated.exclude_destinations}
        vibe_lower = validated.vibe.strip().lower()

        matches = [
            dest
            for dest in _SYNTHETIC_DESTINATIONS
            if dest.name.lower() not in excluded_lower
            and validated.season in dest.best_seasons
            and (vibe_lower in dest.vibe_tags or any(vibe_lower in tag for tag in dest.vibe_tags))
            and dest.estimated_daily_cost_usd * 3 <= validated.max_budget_usd
        ]

        if not matches:
            err = ToolErrorResponse(
                error_code="NO_DESTINATIONS_MATCHED",
                message=(
                    f"No destinations matched vibe='{validated.vibe}', season='{validated.season}', "
                    f"and budget=${validated.max_budget_usd:,.2f}."
                ),
                recovery_steps=[
                    "Ask the user if they are flexible on the season or travel vibe.",
                    "Try a broader vibe tag ('cultural', 'nature', 'foodie', 'coastal', 'mountain').",
                    "Increase max_budget_usd if aiming for higher-cost regions.",
                ],
            )
            log_outcome(_LOGGER, "discover_candidate_destinations", "no_match", err.model_dump())
            return err.model_dump()

        result = DiscoverDestinationsOutput(candidates=matches, total_found=len(matches))
        log_outcome(
            _LOGGER,
            "discover_candidate_destinations",
            "success",
            {"total_found": result.total_found, "names": [c.name for c in matches]},
        )
        return result.model_dump()


def score_destination_fit(
    destination_name: str,
    duration_days: int,
    max_budget_usd: float,
    preferred_vibes: list[str] | None = None,
) -> dict[str, Any]:
    """Score how well a candidate destination fits the traveler's duration, budget, and vibes.

    Args:
        destination_name: Name of the candidate destination from discovery results.
        duration_days: Planned trip duration in days (1 to 30).
        max_budget_usd: Maximum total trip budget in USD.
        preferred_vibes: Optional list of traveler vibe tags from profile or request.

    Returns:
        Structured dictionary matching ScoreDestinationFitOutput or ToolErrorResponse.
    """
    raw_params = {
        "destination_name": destination_name,
        "duration_days": duration_days,
        "max_budget_usd": max_budget_usd,
        "preferred_vibes": preferred_vibes or [],
    }
    log_intent(_LOGGER, "score_destination_fit", raw_params)

    with traced_span("tool.score_destination_fit", {"destination": destination_name}):
        try:
            validated = ScoreDestinationFitInput(**raw_params)
        except ValidationError as exc:
            err = ToolErrorResponse(
                error_code="INVALID_SCORE_INPUT",
                message=f"Invalid scoring input: {exc.errors()[0]['msg']}",
                recovery_steps=[
                    "Provide duration_days between 1 and 30.",
                    "Ensure max_budget_usd is greater than 0.",
                ],
            )
            log_outcome(_LOGGER, "score_destination_fit", "error", err.model_dump())
            return err.model_dump()

        dest = next(
            (d for d in _SYNTHETIC_DESTINATIONS if d.name.lower() == validated.destination_name.lower()),
            None,
        )
        if dest is None:
            err = ToolErrorResponse(
                error_code="UNKNOWN_DESTINATION",
                message=f"Destination '{validated.destination_name}' is not in the TripCraft catalog.",
                recovery_steps=[
                    "Call `discover_candidate_destinations` first to list supported destinations.",
                    "Pick one of the returned destination names.",
                ],
            )
            log_outcome(_LOGGER, "score_destination_fit", "error", err.model_dump())
            return err.model_dump()

        estimated_flight = 550.0
        estimated_total = round(dest.estimated_daily_cost_usd * validated.duration_days + estimated_flight, 2)
        within_budget = estimated_total <= validated.max_budget_usd

        pref_set = {v.lower() for v in validated.preferred_vibes}
        vibe_overlap = len(pref_set.intersection(dest.vibe_tags))
        base_score = 70.0 + min(20.0, vibe_overlap * 10.0)
        budget_bonus = 10.0 if within_budget else -25.0
        fit_score = max(0.0, min(100.0, round(base_score + budget_bonus, 1)))

        rationale = (
            f"{dest.name} ({dest.country}) estimated at ${estimated_total:,.2f} for "
            f"{validated.duration_days} days (including ~${estimated_flight:,.0f} synthetic airfare). "
            f"{'Fits within' if within_budget else 'Exceeds'} the ${validated.max_budget_usd:,.2f} budget."
        )
        output = ScoreDestinationFitOutput(
            destination_name=dest.name,
            fit_score=fit_score,
            estimated_total_cost_usd=estimated_total,
            within_budget=within_budget,
            rationale=rationale,
        )
        log_outcome(_LOGGER, "score_destination_fit", "success", output.model_dump())
        return output.model_dump()
