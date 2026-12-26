"""Explicit Pydantic JSON schemas for all TripCraft tool inputs, outputs, and guided errors."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ToolErrorResponse(BaseModel):
    """Guided error response returned to the LLM with actionable recovery steps."""

    ok: Literal[False] = False
    error_code: str = Field(..., description="Machine-readable error identifier.")
    message: str = Field(..., description="Human-readable explanation of what went wrong.")
    recovery_steps: list[str] = Field(
        ...,
        description="Concrete next steps the agent should take or ask the user to resolve the issue.",
    )


class DiscoverDestinationsInput(BaseModel):
    """Input schema for discovering synthetic candidate travel destinations."""

    vibe: str = Field(
        ...,
        min_length=2,
        description="Travel style or theme, e.g. 'coastal', 'cultural', 'mountain', 'foodie'.",
    )
    season: Literal["spring", "summer", "autumn", "winter"] = Field(
        ...,
        description="Target travel season.",
    )
    max_budget_usd: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Maximum total trip budget in USD.",
    )
    exclude_destinations: list[str] = Field(
        default_factory=list,
        description="Previously visited or excluded destination names to filter out.",
    )


class CandidateDestination(BaseModel):
    """A single synthetic destination candidate."""

    name: str
    country: str
    vibe_tags: list[str]
    best_seasons: list[str]
    estimated_daily_cost_usd: float
    highlight: str


class DiscoverDestinationsOutput(BaseModel):
    """Output schema for destination discovery."""

    ok: Literal[True] = True
    candidates: list[CandidateDestination]
    total_found: int


class ScoreDestinationFitInput(BaseModel):
    """Input schema for scoring how well a destination fits traveler constraints."""

    destination_name: str = Field(..., min_length=2, description="Name of candidate destination.")
    duration_days: int = Field(..., ge=1, le=30, description="Length of trip in days.")
    max_budget_usd: float = Field(..., gt=0, description="Maximum total trip budget in USD.")
    preferred_vibes: list[str] = Field(
        default_factory=list,
        description="Traveler's preferred vibes from current or past sessions.",
    )


class ScoreDestinationFitOutput(BaseModel):
    """Output schema for destination fit scoring."""

    ok: Literal[True] = True
    destination_name: str
    fit_score: float = Field(..., ge=0.0, le=100.0)
    estimated_total_cost_usd: float
    within_budget: bool
    rationale: str


class BuildItineraryInput(BaseModel):
    """Input schema for generating a day-by-day synthetic itinerary."""

    destination_name: str = Field(..., min_length=2, description="Selected destination name.")
    duration_days: int = Field(..., ge=1, le=14, description="Number of days (1-14).")
    interests: list[str] = Field(
        default_factory=list,
        description="Specific traveler interests such as 'museums', 'hiking', 'local food'.",
    )


class ItineraryDay(BaseModel):
    """Single day plan with estimated cost."""

    day: int
    morning: str
    afternoon: str
    evening: str
    estimated_day_cost_usd: float


class BuildItineraryOutput(BaseModel):
    """Output schema for the generated itinerary."""

    ok: Literal[True] = True
    destination_name: str
    days: list[ItineraryDay]
    estimated_lodging_and_activities_usd: float
    estimated_transport_usd: float


class AuditBudgetInput(BaseModel):
    """Input schema for auditing itinerary costs against policy and budget."""

    destination_name: str = Field(..., min_length=2)
    duration_days: int = Field(..., ge=1, le=30)
    lodging_and_activities_usd: float = Field(..., ge=0)
    transport_usd: float = Field(..., ge=0)
    budget_cap_usd: float = Field(..., gt=0)


class AuditBudgetOutput(BaseModel):
    """Output schema for budget compliance audit."""

    ok: Literal[True] = True
    total_estimated_usd: float
    budget_cap_usd: float
    is_compliant: bool
    variance_usd: float
    recommendations: list[str]


class BookingPaymentInput(BaseModel):
    """Input schema for high-stakes synthetic booking execution."""

    destination_name: str = Field(..., min_length=2)
    total_amount_usd: float = Field(..., gt=0, le=25000)
    itinerary_reference: str = Field(..., min_length=3)


class BookingPaymentOutput(BaseModel):
    """Output schema for mock booking payment."""

    ok: Literal[True] = True
    booking_id: str
    status: Literal["CONFIRMED", "CANCELLED_BY_HUMAN"]
    charged_usd: float
    message: str


class ExpenseClaimInput(BaseModel):
    """Input schema for submitting a synthetic expense reimbursement claim."""

    trip_title: str = Field(..., min_length=3)
    amount_usd: float = Field(..., gt=0, le=25000)
    cost_center: str = Field(..., min_length=2, description="Synthetic cost center code.")


class ExpenseClaimOutput(BaseModel):
    """Output schema for expense claim submission."""

    ok: Literal[True] = True
    claim_id: str
    status: Literal["SUBMITTED", "CANCELLED_BY_HUMAN"]
    amount_usd: float
    message: str
