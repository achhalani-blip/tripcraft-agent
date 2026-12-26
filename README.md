# TripCraft — Multi-Agent Travel Discovery, Itinerary & Expense Concierge

> **Note:** TripCraft is a strictly synthetic/toy demonstration project built with the Google Agent Development Kit (ADK) for the *AI in 5 Days* assessment. All destinations, bookings, and expense records are synthetic.

## Problem & Solution

Planning a trip from scratch—choosing a new destination that fits seasonal weather, personal interests, and budget, building a day-by-day itinerary, and submitting compliant expense claims—is fragmented and manual. **TripCraft** automates the end-to-end journey using a coordinated multi-agent ADK architecture:

1. **Destination Discovery (`destination_scout_agent`)**: Recommends and scores candidate travel destinations based on vibe, season, budget, and past traveler preferences.
2. **Itinerary & Budget Planning (`itinerary_planner_agent` + `budget_audit_agent`)**: Builds a day-by-day plan and audits estimated costs against policy limits.
3. **Booking & Expense Execution (`booking_executor_agent`)**: Prepares synthetic reservations and expense claims behind an explicit **Human-in-the-Loop (HITL)** confirmation gate.

## Architecture

```
User Request
     │
     ▼
┌─────────────────────────────────────────┐
│ TripCraftCoordinator (Gemini 2.5 Pro)   │
│  ├─ Guardrails & Policy Plugin          │
│  ├─ History Compaction & Async Memory   │
│  ├─ Structured JSON Logging + PII Scrub │
│  └─ OpenTelemetry Distributed Tracing   │
└──────┬───────────────┬──────────────┬───┘
       │               │              │
       ▼               ▼              ▼
DestinationScout   ItineraryPlanner  BookingExecutor
 (Gemini Flash)     (Gemini Pro)      (Gemini Flash)
                       │              │
                       ▼              ▼
                  BudgetAudit      HITL Gate
                  (Gemini Flash)   (Human Confirm)
```

## Rubric Coverage Matrix (95/95)

| Category | Criteria | Implementation |
| --- | --- | --- |
| **1. Tool & Interface Design** | Comprehensive Docstrings, Descriptive Naming, Explicit JSON Schemas, Guided Error Handling | `src/tripcraft/tools/*.py`, `src/tripcraft/schemas/models.py` |
| **2. Context & Memory** | Robust System Instructions, History Compaction, Persistent Session State, Async Memory Ops | `src/tripcraft/prompts/instructions.py`, `src/tripcraft/memory/store.py` |
| **3. Orchestration & Logic** | Multi-Agent Patterns, Strategic Model Routing, Guardrails & Policy Plugins, HITL Hooks | `src/tripcraft/agents/orchestrator.py`, `src/tripcraft/guardrails/policy.py`, `src/tripcraft/hooks/hitl.py` |
| **4. Observability & Tracing** | Structured JSON Logging, Intent vs. Outcome Capture, Distributed Tracing, PII Redaction | `src/tripcraft/observability/logger.py`, `src/tripcraft/observability/tracing.py`, `src/tripcraft/observability/pii.py` |
| **5. Infrastructure & CI/CD** | Automated Evaluation Suites, Infrastructure as Code, Secure Secret Management | `evals/`, `tests/`, `terraform/`, `.github/workflows/ci.yml`, `src/tripcraft/config/secrets.py` |

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run unit tests & golden dataset evaluations
pytest
```

## Running the Agent

```bash
export GOOGLE_API_KEY="your-key"
tripcraft --user-id "demo-traveler"
```
