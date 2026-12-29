"""Typed ADK function tools with Pydantic input/output validation."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field, ValidationError

from app.curriculum import QUESTION_BANK, TOPICS, get_question_by_id

if TYPE_CHECKING:
    from google.adk.tools import ToolContext


# ---------------------------------------------------------------------------
# Pydantic Input / Output Schemas
# ---------------------------------------------------------------------------


class TopicSummary(BaseModel):
    """Summary metadata for a single curriculum topic."""

    topic_id: str = Field(..., description="Unique identifier for the topic.")
    title: str = Field(..., description="Human-readable topic title.")
    summary: str = Field(..., description="Brief overview of what the topic covers.")


class ListTopicsOutput(BaseModel):
    """Structured output for list_study_topics."""

    status: Literal["success"] = "success"
    topics: list[TopicSummary] = Field(..., description="Available curriculum topics.")


class TopicLessonInput(BaseModel):
    """Validated input for get_topic_lesson."""

    topic: str = Field(..., min_length=1, description="Topic ID to look up.")


class TopicLessonOutput(BaseModel):
    """Structured output for get_topic_lesson."""

    status: Literal["success"] = "success"
    topic_id: str = Field(..., description="Normalized topic identifier.")
    title: str = Field(..., description="Human-readable topic title.")
    lesson: str = Field(..., description="Concise lesson content.")


class GenerateQuizInput(BaseModel):
    """Validated input for generate_quiz_question."""

    topic: str = Field(..., min_length=1, description="Topic ID for the quiz question.")
    difficulty: Literal["easy", "medium", "hard"] = Field(
        ..., description="Target difficulty level: easy, medium, or hard."
    )


class GenerateQuizOutput(BaseModel):
    """Structured output for generate_quiz_question."""

    status: Literal["success"] = "success"
    question_id: str = Field(..., description="Unique ID of the selected question.")
    topic: str = Field(..., description="Topic ID of the question.")
    difficulty: Literal["easy", "medium", "hard"] = Field(..., description="Question difficulty.")
    prompt: str = Field(..., description="The question text.")
    options: list[str] = Field(..., description="Four multiple-choice options labeled A-D.")


class GradeAnswerInput(BaseModel):
    """Validated input for grade_quiz_answer."""

    question_id: str = Field(..., min_length=1, description="ID of the active quiz question.")
    user_answer: Literal["A", "B", "C", "D"] = Field(
        ..., description="Learner's single-letter answer choice (A, B, C, or D)."
    )


class GradeAnswerOutput(BaseModel):
    """Structured output for grade_quiz_answer."""

    status: Literal["success"] = "success"
    question_id: str = Field(..., description="ID of the graded question.")
    is_correct: bool = Field(..., description="Whether the learner answered correctly.")
    correct_answer: str = Field(..., description="The correct option letter.")
    explanation: str = Field(..., description="Detailed explanation of the answer.")
    streak: int = Field(..., ge=0, description="Updated consecutive correct answer streak.")
    recommended_next_difficulty: Literal["easy", "medium", "hard"] = Field(
        ..., description="Adaptive difficulty recommendation for the next question."
    )


class SaveNoteInput(BaseModel):
    """Validated input for save_study_note."""

    topic: str = Field(..., min_length=1, description="Topic ID to associate with the note.")
    note: str = Field(
        ..., min_length=1, max_length=500, description="Concise study takeaway (1-500 chars)."
    )


class SaveNoteOutput(BaseModel):
    """Structured output for save_study_note."""

    status: Literal["success"] = "success"
    topic: str = Field(..., description="Normalized topic ID.")
    total_notes_for_topic: int = Field(..., ge=1, description="Total saved notes for this topic.")


class ToolErrorOutput(BaseModel):
    """Standardized error payload returned to the LLM for graceful recovery."""

    status: Literal["error"] = "error"
    message: str = Field(..., description="Actionable error explanation for the model.")


# ---------------------------------------------------------------------------
# ADK Function Tools
# ---------------------------------------------------------------------------


def list_study_topics() -> dict:
    """Lists all available curriculum study topics.

    Returns:
        dict: A JSON-serializable dictionary matching ListTopicsOutput containing
        `status` ("success") and `topics` (list of `topic_id`, `title`, `summary`).
    """
    topics = [
        TopicSummary(topic_id=topic_id, title=info["title"], summary=info["summary"])
        for topic_id, info in TOPICS.items()
    ]
    return ListTopicsOutput(topics=topics).model_dump()


def get_topic_lesson(topic: str, tool_context: ToolContext) -> dict:
    """Retrieves a concise study lesson for the requested topic ID.

    Args:
        topic: The topic identifier (e.g., 'python_basics', 'algorithms',
            'ai_agents', or 'cloud_basics').

    Returns:
        dict: A dictionary matching TopicLessonOutput (`status`, `topic_id`,
        `title`, `lesson`) or ToolErrorOutput if the topic is invalid.
    """
    try:
        validated = TopicLessonInput(topic=topic.strip().lower())
    except ValidationError as exc:
        return ToolErrorOutput(message=f"Invalid topic input: {exc.errors()[0]['msg']}").model_dump()

    if validated.topic not in TOPICS:
        return ToolErrorOutput(
            message=f"Unknown topic '{topic}'. Valid topics: {', '.join(TOPICS.keys())}."
        ).model_dump()

    tool_context.state["active_topic"] = validated.topic
    info = TOPICS[validated.topic]
    return TopicLessonOutput(
        topic_id=validated.topic,
        title=info["title"],
        lesson=info["lesson"],
    ).model_dump()


def generate_quiz_question(
    topic: str,
    difficulty: str,
    tool_context: ToolContext,
) -> dict:
    """Generates an adaptive multiple-choice quiz question for a topic and difficulty.

    Args:
        topic: The topic identifier (e.g., 'python_basics', 'algorithms',
            'ai_agents', or 'cloud_basics').
        difficulty: Target difficulty level; must be one of 'easy', 'medium', or 'hard'.

    Returns:
        dict: A dictionary matching GenerateQuizOutput (`status`, `question_id`,
        `topic`, `difficulty`, `prompt`, `options`) or ToolErrorOutput on invalid input.
    """
    try:
        validated = GenerateQuizInput(
            topic=topic.strip().lower(),
            difficulty=difficulty.strip().lower(),  # type: ignore[arg-type]
        )
    except ValidationError:
        return ToolErrorOutput(
            message=f"Invalid difficulty '{difficulty}'. Choose from: easy, medium, hard."
        ).model_dump()

    if validated.topic not in TOPICS:
        return ToolErrorOutput(
            message=f"Unknown topic '{topic}'. Valid topics: {', '.join(TOPICS.keys())}."
        ).model_dump()

    asked_ids: list[str] = list(tool_context.state.get("asked_question_ids", []))
    candidates = [
        q
        for q in QUESTION_BANK
        if q.topic == validated.topic
        and q.difficulty == validated.difficulty
        and q.question_id not in asked_ids
    ]

    if not candidates:
        candidates = [
            q for q in QUESTION_BANK if q.topic == validated.topic and q.question_id not in asked_ids
        ]
    if not candidates:
        candidates = [q for q in QUESTION_BANK if q.topic == validated.topic]

    selected = candidates[0]
    asked_ids.append(selected.question_id)
    tool_context.state["asked_question_ids"] = asked_ids
    tool_context.state["active_topic"] = validated.topic
    tool_context.state["active_question_id"] = selected.question_id

    return GenerateQuizOutput(
        question_id=selected.question_id,
        topic=selected.topic,
        difficulty=selected.difficulty,  # type: ignore[arg-type]
        prompt=selected.prompt,
        options=selected.options,
    ).model_dump()


def grade_quiz_answer(
    question_id: str,
    user_answer: str,
    tool_context: ToolContext,
) -> dict:
    """Grades a learner's answer, updates mastery and streak, and adapts difficulty.

    Args:
        question_id: The unique identifier of the active quiz question.
        user_answer: The learner's selected option letter ('A', 'B', 'C', or 'D').

    Returns:
        dict: A dictionary matching GradeAnswerOutput (`status`, `question_id`,
        `is_correct`, `correct_answer`, `explanation`, `streak`,
        `recommended_next_difficulty`) or ToolErrorOutput if invalid.
    """
    cleaned_answer = user_answer.strip().upper()[:1]
    try:
        validated = GradeAnswerInput(
            question_id=question_id.strip(),
            user_answer=cleaned_answer,  # type: ignore[arg-type]
        )
    except ValidationError:
        return ToolErrorOutput(
            message="Please provide a valid question_id and single-letter option: A, B, C, or D."
        ).model_dump()

    question = get_question_by_id(validated.question_id)
    if question is None:
        return ToolErrorOutput(
            message=f"Question '{question_id}' was not found. Generate a new question first."
        ).model_dump()

    is_correct = validated.user_answer == question.correct_answer

    stats: dict = dict(tool_context.state.get("user:topic_stats", {}))
    topic_stat = dict(stats.get(question.topic, {"correct": 0, "total": 0}))
    topic_stat["total"] += 1
    if is_correct:
        topic_stat["correct"] += 1
    stats[question.topic] = topic_stat
    tool_context.state["user:topic_stats"] = stats

    streak = int(tool_context.state.get("user:streak", 0))
    streak = streak + 1 if is_correct else 0
    tool_context.state["user:streak"] = streak

    if streak >= 2:
        next_difficulty: Literal["easy", "medium", "hard"] = "hard"
    elif is_correct:
        next_difficulty = "medium"
    else:
        next_difficulty = "easy"

    tool_context.state["user:recommended_difficulty"] = next_difficulty

    return GradeAnswerOutput(
        question_id=question.question_id,
        is_correct=is_correct,
        correct_answer=question.correct_answer,
        explanation=question.explanation,
        streak=streak,
        recommended_next_difficulty=next_difficulty,
    ).model_dump()


def save_study_note(topic: str, note: str, tool_context: ToolContext) -> dict:
    """Saves a concise learner study note to persistent user state.

    Args:
        topic: The topic identifier to file the note under.
        note: The learner's takeaway note text (1 to 500 characters).

    Returns:
        dict: A dictionary matching SaveNoteOutput (`status`, `topic`,
        `total_notes_for_topic`) or ToolErrorOutput if validation fails.
    """
    try:
        validated = SaveNoteInput(topic=topic.strip().lower(), note=note.strip())
    except ValidationError as exc:
        return ToolErrorOutput(
            message=f"Invalid note input: {exc.errors()[0]['msg']}"
        ).model_dump()

    if validated.topic not in TOPICS:
        return ToolErrorOutput(
            message=f"Unknown topic '{topic}'. Valid topics: {', '.join(TOPICS.keys())}."
        ).model_dump()

    notes: dict[str, list[str]] = dict(tool_context.state.get("user:notes", {}))
    topic_notes = list(notes.get(validated.topic, []))
    topic_notes.append(validated.note)
    notes[validated.topic] = topic_notes[-10:]
    tool_context.state["user:notes"] = notes

    return SaveNoteOutput(
        topic=validated.topic,
        total_notes_for_topic=len(notes[validated.topic]),
    ).model_dump()


def get_progress_summary(tool_context: ToolContext) -> dict:
    """Returns the learner's overall accuracy, per-topic mastery, streak, and notes.

    Returns:
        dict: A dictionary containing `status`, `total_answered`, `total_correct`,
        `overall_accuracy_pct`, `current_streak`, `topic_stats`, `weakest_topic`,
        and `saved_notes`.
    """
    stats: dict = dict(tool_context.state.get("user:topic_stats", {}))
    notes: dict = dict(tool_context.state.get("user:notes", {}))
    streak = int(tool_context.state.get("user:streak", 0))

    total_answered = sum(s.get("total", 0) for s in stats.values())
    total_correct = sum(s.get("correct", 0) for s in stats.values())
    overall_accuracy = round((total_correct / total_answered) * 100, 1) if total_answered else 0.0

    weakest_topic = None
    lowest_acc = 101.0
    for topic_id, s in stats.items():
        if s.get("total", 0) > 0:
            acc = (s["correct"] / s["total"]) * 100
            if acc < lowest_acc:
                lowest_acc = acc
                weakest_topic = topic_id

    return {
        "status": "success",
        "total_answered": total_answered,
        "total_correct": total_correct,
        "overall_accuracy_pct": overall_accuracy,
        "current_streak": streak,
        "topic_stats": stats,
        "weakest_topic": weakest_topic,
        "saved_notes": notes,
    }


def reset_study_progress(confirm_scope: str, tool_context: ToolContext) -> dict:
    """Resets the learner's saved quiz progress and streak (requires human confirmation).

    Args:
        confirm_scope: Scope to reset; must be 'all' or 'quiz_only'.

    Returns:
        dict: Confirmation status and cleared fields, or ToolErrorOutput on invalid scope.
    """
    scope = confirm_scope.strip().lower()
    if scope not in {"all", "quiz_only"}:
        return ToolErrorOutput(
            message="Invalid confirm_scope. Specify 'all' or 'quiz_only'."
        ).model_dump()

    tool_context.state["user:streak"] = 0
    tool_context.state["user:recommended_difficulty"] = "easy"
    tool_context.state["user:topic_stats"] = {}
    tool_context.state["asked_question_ids"] = []
    if scope == "all":
        tool_context.state["user:notes"] = {}

    return {
        "status": "success",
        "reset_scope": scope,
        "message": f"Study progress ({scope}) has been reset.",
    }
