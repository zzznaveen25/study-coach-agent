"""State initialization and cross-session memory helpers."""

from __future__ import annotations

from google.adk.agents.callback_context import CallbackContext


async def initialize_learner_state(callback_context: CallbackContext) -> None:
    """Initializes required session and user state keys before agent execution."""
    state = callback_context.state
    if "active_topic" not in state:
        state["active_topic"] = "none"
    if "asked_question_ids" not in state:
        state["asked_question_ids"] = []
    if "user:streak" not in state:
        state["user:streak"] = 0
    if "user:recommended_difficulty" not in state:
        state["user:recommended_difficulty"] = "easy"
    if "user:topic_stats" not in state:
        state["user:topic_stats"] = {}
    if "user:notes" not in state:
        state["user:notes"] = {}


async def persist_session_to_memory(callback_context: CallbackContext) -> None:
    """Persists completed turn events into ADK MemoryService when available."""
    try:
        await callback_context.add_session_to_memory()
    except Exception:
        # Gracefully skip if running in a unit test or without a configured MemoryService.
        return None
