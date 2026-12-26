"""Command-line interface for running TripCraft interactively."""

from __future__ import annotations

import argparse
import asyncio
import os
import uuid

from tripcraft.agents.orchestrator import TripCraftRuntime
from tripcraft.config.secrets import get_secret, load_runtime_config
from tripcraft.memory.store import PersistentMemoryStore
from tripcraft.observability.logger import configure_logging
from tripcraft.observability.tracing import configure_tracing


async def _interactive_loop(user_id: str, session_id: str) -> None:
    cfg = load_runtime_config()
    os.environ.setdefault("GOOGLE_API_KEY", get_secret("GOOGLE_API_KEY", cfg.gcp_project_id))

    runtime = TripCraftRuntime(memory_store=PersistentMemoryStore(cfg.db_path))
    print(f"TripCraft Concierge ready (user={user_id}, session={session_id}). Type 'exit' to quit.\n")

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break
        if not user_input:
            continue
        reply = await runtime.handle_turn(user_id=user_id, session_id=session_id, user_message=user_input)
        print(f"\nTripCraft: {reply}\n")


def main() -> None:
    """Entrypoint for the `tripcraft` CLI."""
    parser = argparse.ArgumentParser(description="Run the TripCraft multi-agent travel concierge.")
    parser.add_argument("--user-id", default="demo-traveler", help="Traveler profile ID.")
    parser.add_argument(
        "--session-id",
        default=f"sess-{uuid.uuid4().hex[:8]}",
        help="Session ID for persistent conversation state.",
    )
    args = parser.parse_args()

    configure_logging()
    configure_tracing()
    asyncio.run(_interactive_loop(user_id=args.user_id, session_id=args.session_id))


if __name__ == "__main__":
    main()
