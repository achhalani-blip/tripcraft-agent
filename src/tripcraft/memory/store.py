"""Persistent session state, history compaction, and async memory consolidation."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tripcraft.observability.logger import get_logger
from tripcraft.observability.pii import redact_pii_payload, redact_pii_text

_LOGGER = get_logger("memory_store")


class PersistentMemoryStore:
    """SQLite-backed session history, traveler profile, and compacted memory store."""

    def __init__(self, db_path: str | Path = "tripcraft_memory.db") -> None:
        self._db_path = str(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS session_turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    estimated_tokens INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS session_summaries (
                    session_id TEXT PRIMARY KEY,
                    summary TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS traveler_profiles (
                    user_id TEXT PRIMARY KEY,
                    preferences_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Fast heuristic token estimator (~4 chars per token)."""
        return max(1, len(text) // 4)

    def append_turn(self, session_id: str, role: str, content: str) -> None:
        """Persist a PII-scrubbed conversation turn."""
        scrubbed = redact_pii_text(content)
        tokens = self.estimate_tokens(scrubbed)
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO session_turns (session_id, role, content, estimated_tokens, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, role, scrubbed, tokens, now),
            )
            conn.commit()

    def get_turns(self, session_id: str) -> list[dict[str, Any]]:
        """Retrieve all active turns for a session in chronological order."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, role, content, estimated_tokens, created_at
                FROM session_turns
                WHERE session_id = ?
                ORDER BY id ASC
                """,
                (session_id,),
            ).fetchall()
        return [
            {
                "id": r[0],
                "role": r[1],
                "content": r[2],
                "estimated_tokens": r[3],
                "created_at": r[4],
            }
            for r in rows
        ]

    def get_summary(self, session_id: str) -> str:
        """Return the compacted summary for older turns in this session."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT summary FROM session_summaries WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return row[0] if row else ""

    def compact_history(
        self,
        session_id: str,
        max_tokens: int = 1200,
        keep_recent_turns: int = 4,
    ) -> dict[str, Any]:
        """Compact older conversation turns when token usage exceeds max_tokens.

        Uses a sliding window: keeps the newest `keep_recent_turns` verbatim and
        summarizes older turns into `session_summaries`.
        """
        turns = self.get_turns(session_id)
        total_tokens = sum(t["estimated_tokens"] for t in turns)
        if total_tokens <= max_tokens or len(turns) <= keep_recent_turns:
            return {"compacted": False, "total_tokens": total_tokens, "kept_turns": len(turns)}

        to_compact = turns[:-keep_recent_turns]
        existing_summary = self.get_summary(session_id)
        snippets = [f"{t['role']}: {t['content'][:160]}" for t in to_compact]
        combined = (existing_summary + "\n" if existing_summary else "") + "\n".join(snippets)
        # Bound summary size to prevent unbounded summary growth
        new_summary = combined[-1500:]
        now = datetime.now(timezone.utc).isoformat()
        oldest_kept_id = turns[-keep_recent_turns]["id"]

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO session_summaries (session_id, summary, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    summary = excluded.summary,
                    updated_at = excluded.updated_at
                """,
                (session_id, new_summary, now),
            )
            conn.execute(
                "DELETE FROM session_turns WHERE session_id = ? AND id < ?",
                (session_id, oldest_kept_id),
            )
            conn.commit()

        _LOGGER.info(
            "history_compacted",
            session_id=session_id,
            compacted_turns=len(to_compact),
            kept_turns=keep_recent_turns,
        )
        return {
            "compacted": True,
            "compacted_turns": len(to_compact),
            "kept_turns": keep_recent_turns,
        }

    def get_traveler_profile(self, user_id: str) -> dict[str, Any]:
        """Load persisted traveler preferences (budget, interests, past destinations)."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT preferences_json FROM traveler_profiles WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if not row:
            return {"preferred_vibes": [], "past_destinations": [], "default_budget_usd": 2500.0}
        return json.loads(row[0])

    def save_traveler_profile(self, user_id: str, preferences: dict[str, Any]) -> None:
        """Persist PII-scrubbed traveler preferences."""
        safe_prefs = redact_pii_payload(preferences)
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO traveler_profiles (user_id, preferences_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    preferences_json = excluded.preferences_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, json.dumps(safe_prefs), now),
            )
            conn.commit()

    async def consolidate_memory_async(
        self,
        user_id: str,
        session_id: str,
        new_destination: str | None = None,
        new_vibes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Run memory consolidation & history compaction asynchronously without blocking UI."""
        await asyncio.sleep(0)  # Yield control to event loop
        profile = self.get_traveler_profile(user_id)
        if new_destination and new_destination not in profile["past_destinations"]:
            profile["past_destinations"].append(new_destination)
        if new_vibes:
            for vibe in new_vibes:
                if vibe not in profile["preferred_vibes"]:
                    profile["preferred_vibes"].append(vibe)
        self.save_traveler_profile(user_id, profile)
        compaction_result = self.compact_history(session_id)
        _LOGGER.info(
            "async_memory_consolidated",
            user_id=user_id,
            session_id=session_id,
            compacted=compaction_result["compacted"],
        )
        return {"profile": profile, "compaction": compaction_result}

    def schedule_async_consolidation(
        self,
        user_id: str,
        session_id: str,
        new_destination: str | None = None,
        new_vibes: list[str] | None = None,
    ) -> asyncio.Task[dict[str, Any]]:
        """Schedule background memory consolidation as a non-blocking asyncio Task."""
        return asyncio.create_task(
            self.consolidate_memory_async(
                user_id=user_id,
                session_id=session_id,
                new_destination=new_destination,
                new_vibes=new_vibes,
            )
        )
