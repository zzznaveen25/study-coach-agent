"""Typed ADK function tools for the Study Coach Agent."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.curriculum import QUESTION_BANK, TOPICS, get_question_by_id

if TYPE_CHECKING:
    from google.adk.tools import ToolContext

VALID_DIFFICULTIES = ("easy", "medium", "hard")


def list_study_topics() -> dict:
    """Lists all available study topics with their IDs, titles, and summaries."""
    topics = [
        {"topic_id": topic_id, "title": info["title"], "summary": info["summary"]}
        for topic_id, info in TOPICS.items()
    ]
    return {"status": "success", "topics": topics}


def get_topic_lesson(topic: str, tool_context: ToolContext) -> dict:
    """Retrieves the concise study lesson for a given topic ID."""
    normalized = topic.strip().lower()
    if normalized not in TOPICS:
        return {
            "status": "error",
            "message": f"Unknown topic '{topic}'. Valid topics: {', '.join(TOPICS.keys())}.",
        }

    tool_context.state["active_topic"] = normalized
    info = TOPICS[normalized]
    return {
        "status": "success",
        "topic_id": normalized,
        "title": info["title"],
        "lesson": info["lesson"],
    }


def generate_quiz_question(
    topic: str,
    difficulty: str,
    tool_context: ToolContext,
) -> dict:
    """Generates an adaptive multiple-choice quiz question for a topic and difficulty."""
    normalized_topic = topic.strip().lower()
    normalized_diff = difficulty.strip().lower()

    if normalized_topic not in TOPICS:
        return {
            "status": "error",
            "message": f"Unknown topic '{topic}'. Valid topics: {', '.join(TOPICS.keys())}.",
        }
    if normalized_diff not in VALID_DIFFICULTIES:
        return {
            "status": "error",
            "message": f"Invalid difficulty '{difficulty}'. Choose from: easy, medium, hard.",
        }

    asked_ids: list[str] = list(tool_context.state.get("asked_question_ids", []))
    candidates = [
        q
        for q in QUESTION_BANK
        if q.topic == normalized_topic
        and q.difficulty == normalized_diff
        and q.question_id not in asked_ids
    ]

    # Fallback: allow any difficulty in the topic not yet asked, then reset topic history.
    if not candidates:
        candidates = [
            q for q in QUESTION_BANK if q.topic == normalized_topic and q.question_id not in asked_ids
        ]
    if not candidates:
        candidates = [q for q in QUESTION_BANK if q.topic == normalized_topic]

    selected = candidates[0]
    asked_ids.append(selected.question_id)
    tool_context.state["asked_question_ids"] = asked_ids
    tool_context.state["active_topic"] = normalized_topic
    tool_context.state["active_question_id"] = selected.question_id

    return {
        "status": "success",
        "question_id": selected.question_id,
        "topic": selected.topic,
        "difficulty": selected.difficulty,
        "prompt": selected.prompt,
        "options": selected.options,
    }


def grade_quiz_answer(
    question_id: str,
    user_answer: str,
    tool_context: ToolContext,
) -> dict:
    """Grades a learner's answer, updates mastery and streak in user state, and recommends next difficulty."""
    question = get_question_by_id(question_id.strip())
    if question is None:
        return {
            "status": "error",
            "message": f"Question '{question_id}' was not found. Generate a new question first.",
        }

    cleaned_answer = user_answer.strip().upper()[:1]
    if cleaned_answer not in {"A", "B", "C", "D"}:
        return {
            "status": "error",
            "message": "Please provide a single-letter option: A, B, C, or D.",
        }

    is_correct = cleaned_answer == question.correct_answer

    # Update cross-session user state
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

    # Adaptive difficulty recommendation
    if streak >= 2:
        next_difficulty = "hard"
    elif is_correct:
        next_difficulty = "medium"
    else:
        next_difficulty = "easy"

    tool_context.state["user:recommended_difficulty"] = next_difficulty

    return {
        "status": "success",
        "question_id": question.question_id,
        "is_correct": is_correct,
        "correct_answer": question.correct_answer,
        "explanation": question.explanation,
        "streak": streak,
        "recommended_next_difficulty": next_difficulty,
    }


def save_study_note(topic: str, note: str, tool_context: ToolContext) -> dict:
    """Saves a concise learner study note to persistent user state."""
    normalized_topic = topic.strip().lower()
    if normalized_topic not in TOPICS:
        return {
            "status": "error",
            "message": f"Unknown topic '{topic}'. Valid topics: {', '.join(TOPICS.keys())}.",
        }
    cleaned_note = note.strip()
    if not cleaned_note:
        return {"status": "error", "message": "Note cannot be empty."}
    if len(cleaned_note) > 500:
        return {"status": "error", "message": "Keep study notes under 500 characters."}

    notes: dict[str, list[str]] = dict(tool_context.state.get("user:notes", {}))
    topic_notes = list(notes.get(normalized_topic, []))
    topic_notes.append(cleaned_note)
    notes[normalized_topic] = topic_notes[-10:]  # Keep latest 10 notes per topic
    tool_context.state["user:notes"] = notes

    return {
        "status": "success",
        "topic": normalized_topic,
        "total_notes_for_topic": len(notes[normalized_topic]),
    }


def get_progress_summary(tool_context: ToolContext) -> dict:
    """Returns the learner's overall accuracy, per-topic mastery, streak, and saved notes."""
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
