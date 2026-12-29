"""Multi-agent orchestration with strategic model routing, HITL confirmation, and guardrails."""

from __future__ import annotations

import os

from google.adk.agents import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps import App, ResumabilityConfig
from google.adk.apps.app import EventsCompactionConfig
from google.adk.apps.llm_event_summarizer import LlmEventSummarizer
from google.adk.models import Gemini
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools import FunctionTool
from google.adk.tools.preload_memory_tool import PreloadMemoryTool
from google.genai import types

from app.memory import initialize_learner_state, persist_session_to_memory
from app.observability import StudyCoachTelemetryPlugin, configure_telemetry, redact_pii
from app.tools import (
    generate_quiz_question,
    get_progress_summary,
    get_topic_lesson,
    grade_quiz_answer,
    list_study_topics,
    reset_study_progress,
    save_study_note,
)

# Strategic model routing:
# - Reasoning/planning tier for coordinator & curriculum synthesis
# - Fast, low-latency tier for interactive quiz turns & event compaction
PLANNER_MODEL = os.getenv("STUDY_COACH_PLANNER_MODEL", "gemini-2.5-pro")
FAST_MODEL = os.getenv("STUDY_COACH_FAST_MODEL", os.getenv("STUDY_COACH_MODEL", "gemini-3-flash-preview"))
MAX_USER_INPUT_CHARS = 4000

configure_telemetry()


def _extract_last_user_text(llm_request: LlmRequest) -> str:
    """Extracts the latest user message text from an LlmRequest."""
    if not llm_request.contents:
        return ""
    for content in reversed(llm_request.contents):
        if getattr(content, "role", None) == "user" and getattr(content, "parts", None):
            texts = [getattr(part, "text", "") or "" for part in content.parts]
            return " ".join(texts).strip()
    return ""


async def input_guardrail_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
    """Enforces input length limits and redacts PII before calling the model."""
    user_text = _extract_last_user_text(llm_request)
    if len(user_text) > MAX_USER_INPUT_CHARS:
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[
                    types.Part.from_text(
                        text=(
                            f"Your message is too long ({len(user_text)} chars). "
                            f"Please keep study questions under {MAX_USER_INPUT_CHARS} characters."
                        )
                    )
                ],
            )
        )
    if llm_request.contents:
        last = llm_request.contents[-1]
        if getattr(last, "role", None) == "user" and getattr(last, "parts", None):
            for part in last.parts:
                if getattr(part, "text", None):
                    part.text = redact_pii(part.text)
    return None


# Human-in-the-loop (HITL): destructive progress reset requires explicit user confirmation
confirmed_reset_tool = FunctionTool(reset_study_progress, require_confirmation=True)


def create_curriculum_planner() -> Agent:
    """Factory for the curriculum planner sub-agent (uses reasoning tier)."""
    return Agent(
        name="curriculum_planner",
        model=Gemini(model=PLANNER_MODEL),
        description=(
            "Explains study topics, recommends learning paths, saves learner notes, "
            "summarizes overall progress, and handles confirmed progress resets."
        ),
        static_instruction=(
            "You are the Curriculum Planner for Study Coach. "
            "Use `list_study_topics` to show available subjects, `get_topic_lesson` to teach "
            "core concepts concisely, `save_study_note` to record takeaways, "
            "`get_progress_summary` to review mastery and recommend what to study next, and "
            "`reset_study_progress` only when the learner explicitly asks to clear their progress."
        ),
        instruction="Current active topic: {active_topic?}. Recommended difficulty: {user:recommended_difficulty?}.",
        tools=[
            list_study_topics,
            get_topic_lesson,
            save_study_note,
            get_progress_summary,
            confirmed_reset_tool,
        ],
    )


def create_quiz_master() -> Agent:
    """Factory for the adaptive quiz master sub-agent (uses low-latency fast tier)."""
    return Agent(
        name="quiz_master",
        model=Gemini(model=FAST_MODEL),
        description=(
            "Runs interactive multiple-choice quizzes, grades answers, tracks streaks, "
            "and adapts difficulty based on learner performance."
        ),
        static_instruction=(
            "You are the Quiz Master for Study Coach. "
            "Use `generate_quiz_question` to present one question at a time without revealing the answer. "
            "When the learner responds with A, B, C, or D, call `grade_quiz_answer` using the "
            "active question_id, share the explanation clearly, and offer the next question at the "
            "recommended difficulty."
        ),
        instruction=(
            "Active topic: {active_topic?}. Active question ID: {active_question_id?}. "
            "Current streak: {user:streak?}. Recommended difficulty: {user:recommended_difficulty?}."
        ),
        tools=[generate_quiz_question, grade_quiz_answer, get_progress_summary],
    )


root_agent = Agent(
    name="study_coach",
    model=Gemini(model=PLANNER_MODEL),
    description="Coordinator agent that guides learners through lessons, notes, and adaptive quizzes.",
    static_instruction=(
        "You are Study Coach, an encouraging and structured AI tutor. "
        "Route requests about topics, lessons, study plans, notes, progress, or resets to `curriculum_planner`. "
        "Route requests to take a quiz, answer a quiz question, or practice problems to `quiz_master`. "
        "Keep responses concise, educational, and supportive."
    ),
    instruction=(
        "Learner state -> active_topic: {active_topic?}, streak: {user:streak?}, "
        "recommended_difficulty: {user:recommended_difficulty?}."
    ),
    tools=[PreloadMemoryTool()],
    sub_agents=[create_curriculum_planner(), create_quiz_master()],
    before_agent_callback=initialize_learner_state,
    after_agent_callback=persist_session_to_memory,
    before_model_callback=input_guardrail_callback,
)

app = App(
    name="app",
    root_agent=root_agent,
    plugins=[StudyCoachTelemetryPlugin()],
    resumability_config=ResumabilityConfig(is_resumable=True),
    events_compaction_config=EventsCompactionConfig(
        token_threshold=24000,
        event_retention_size=6,
        summarizer=LlmEventSummarizer(llm=Gemini(model=FAST_MODEL)),
    ),
)
