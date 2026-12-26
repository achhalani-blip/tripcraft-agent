"""ADK multi-agent orchestrator with strategic model routing, guardrails, memory, and tracing."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from tripcraft.guardrails.policy import TripCraftPolicyPlugin
from tripcraft.memory.store import PersistentMemoryStore
from tripcraft.observability.logger import get_logger, log_intent, log_outcome
from tripcraft.observability.pii import redact_pii_text
from tripcraft.observability.tracing import traced_span
from tripcraft.prompts.instructions import (
    BOOKING_EXECUTOR_INSTRUCTION,
    BUDGET_AUDIT_INSTRUCTION,
    COORDINATOR_CONSTITUTION,
    DESTINATION_SCOUT_INSTRUCTION,
    ITINERARY_PLANNER_INSTRUCTION,
)
from tripcraft.tools.booking_tools import (
    execute_mock_booking_payment,
    submit_expense_claim,
)
from tripcraft.tools.discovery_tools import (
    discover_candidate_destinations,
    score_destination_fit,
)
from tripcraft.tools.planning_tools import (
    audit_trip_budget_compliance,
    build_day_by_day_itinerary,
)

_LOGGER = get_logger("orchestrator")

# Strategic model routing: Flash for fast lookup/audit/execution, Pro for planning & coordination
MODEL_FLASH = "gemini-2.5-flash"
MODEL_PRO = "gemini-2.5-pro"


@dataclass(frozen=True)
class ModelRoutingConfig:
    """Explicit model routing configuration across specialist agents."""

    coordinator_model: str = MODEL_PRO
    destination_scout_model: str = MODEL_FLASH
    itinerary_planner_model: str = MODEL_PRO
    budget_audit_model: str = MODEL_FLASH
    booking_executor_model: str = MODEL_FLASH


def build_tripcraft_agent(routing: ModelRoutingConfig | None = None) -> LlmAgent:
    """Construct the TripCraft Coordinator and its specialist sub-agents in Google ADK."""
    cfg = routing or ModelRoutingConfig()

    destination_scout = LlmAgent(
        name="destination_scout_agent",
        model=cfg.destination_scout_model,
        description="Discovers and scores new travel destinations matching vibe, season, and budget.",
        instruction=DESTINATION_SCOUT_INSTRUCTION,
        tools=[discover_candidate_destinations, score_destination_fit],
    )

    itinerary_planner = LlmAgent(
        name="itinerary_planner_agent",
        model=cfg.itinerary_planner_model,
        description="Builds day-by-day travel itineraries for a selected destination.",
        instruction=ITINERARY_PLANNER_INSTRUCTION,
        tools=[build_day_by_day_itinerary],
    )

    budget_audit = LlmAgent(
        name="budget_audit_agent",
        model=cfg.budget_audit_model,
        description="Audits trip cost estimates against budget caps and expense policies.",
        instruction=BUDGET_AUDIT_INSTRUCTION,
        tools=[audit_trip_budget_compliance],
    )

    booking_executor = LlmAgent(
        name="booking_executor_agent",
        model=cfg.booking_executor_model,
        description="Executes synthetic bookings and expense claims behind Human-in-the-Loop gates.",
        instruction=BOOKING_EXECUTOR_INSTRUCTION,
        tools=[execute_mock_booking_payment, submit_expense_claim],
    )

    return LlmAgent(
        name="tripcraft_coordinator",
        model=cfg.coordinator_model,
        description="Coordinates destination discovery, itinerary planning, budget audit, and HITL booking.",
        instruction=COORDINATOR_CONSTITUTION,
        sub_agents=[destination_scout, itinerary_planner, budget_audit, booking_executor],
    )


class TripCraftRuntime:
    """High-level runtime wiring ADK Runner, guardrails, persistent memory, and tracing."""

    def __init__(
        self,
        memory_store: PersistentMemoryStore | None = None,
        policy: TripCraftPolicyPlugin | None = None,
        routing: ModelRoutingConfig | None = None,
    ) -> None:
        self.memory = memory_store or PersistentMemoryStore()
        self.policy = policy or TripCraftPolicyPlugin()
        self.root_agent = build_tripcraft_agent(routing=routing)
        self.session_service = InMemorySessionService()
        self.runner = Runner(
            agent=self.root_agent,
            app_name="tripcraft-agent",
            session_service=self.session_service,
        )
        self._bg_tasks: set[asyncio.Task[Any]] = set()

    async def handle_turn(self, user_id: str, session_id: str, user_message: str) -> str:
        """Process one user turn with guardrails, tracing, persistent memory, and compaction."""
        log_intent(_LOGGER, "handle_turn", {"user_id": user_id, "session_id": session_id})

        with traced_span("tripcraft.handle_turn", {"user_id": user_id, "session_id": session_id}):
            input_check = self.policy.check_user_input(user_message)
            if not input_check.allowed:
                log_outcome(_LOGGER, "handle_turn", "blocked", {"reason": input_check.reason})
                return f"Request blocked by TripCraft safety policy: {input_check.reason}"

            self.memory.append_turn(session_id, "user", user_message)
            self.memory.compact_history(session_id)

            existing = await self.session_service.get_session(
                app_name="tripcraft-agent", user_id=user_id, session_id=session_id
            )
            if existing is None:
                await self.session_service.create_session(
                    app_name="tripcraft-agent", user_id=user_id, session_id=session_id
                )

            profile = self.memory.get_traveler_profile(user_id)
            summary = self.memory.get_summary(session_id)
            augmented_prompt = (
                f"[Traveler Profile: {profile}]\n"
                f"[Compacted History Summary: {summary or 'None'}]\n"
                f"User Request: {redact_pii_text(user_message)}"
            )

            content = types.Content(role="user", parts=[types.Part.from_text(text=augmented_prompt)])
            final_text = ""
            async for event in self.runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=content,
            ):
                if event.is_final_response() and event.content and event.content.parts:
                    final_text = "".join(
                        part.text for part in event.content.parts if getattr(part, "text", None)
                    )

            eval_check = self.policy.self_evaluate_response(final_text)
            if not eval_check.allowed:
                log_outcome(_LOGGER, "handle_turn", "self_eval_blocked", {"reason": eval_check.reason})
                return f"Response withheld by self-evaluation guardrail: {eval_check.reason}"

            self.memory.append_turn(session_id, "assistant", final_text)

            # Non-blocking async memory consolidation
            task = self.memory.schedule_async_consolidation(user_id=user_id, session_id=session_id)
            self._bg_tasks.add(task)
            task.add_done_callback(self._bg_tasks.discard)

            log_outcome(_LOGGER, "handle_turn", "success", {"response_chars": len(final_text)})
            return final_text
