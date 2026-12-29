"""Unit tests for curriculum, Pydantic-validated tools, and PII redaction."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.tools import (
    generate_quiz_question,
    get_progress_summary,
    get_topic_lesson,
    grade_quiz_answer,
    list_study_topics,
    reset_study_progress,
    save_study_note,
)


@dataclass
class FakeToolContext:
    """Minimal ToolContext stub for deterministic unit testing."""

    state: dict = field(default_factory=dict)


def test_list_study_topics() -> None:
    result = list_study_topics()
    assert result["status"] == "success"
    topic_ids = {t["topic_id"] for t in result["topics"]}
    assert {"python_basics", "algorithms", "ai_agents", "cloud_basics"} <= topic_ids


def test_get_topic_lesson_valid_and_invalid() -> None:
    ctx = FakeToolContext()
    ok = get_topic_lesson("python_basics", ctx)
    assert ok["status"] == "success"
    assert ctx.state["active_topic"] == "python_basics"

    err = get_topic_lesson("nonexistent_topic", ctx)
    assert err["status"] == "error"

    empty_err = get_topic_lesson("   ", ctx)
    assert empty_err["status"] == "error"


def test_adaptive_quiz_flow_and_streak() -> None:
    ctx = FakeToolContext()
    q = generate_quiz_question("python_basics", "easy", ctx)
    assert q["status"] == "success"
    qid = q["question_id"]
    assert ctx.state["active_question_id"] == qid

    graded = grade_quiz_answer(qid, "C", ctx)
    assert graded["status"] == "success"
    assert graded["is_correct"] is True
    assert graded["streak"] == 1
    assert graded["recommended_next_difficulty"] == "medium"

    q2 = generate_quiz_question("python_basics", "medium", ctx)
    assert q2["question_id"] != qid
    graded2 = grade_quiz_answer(q2["question_id"], "A", ctx)
    assert graded2["is_correct"] is True
    assert graded2["streak"] == 2
    assert graded2["recommended_next_difficulty"] == "hard"

    q3 = generate_quiz_question("python_basics", "hard", ctx)
    graded3 = grade_quiz_answer(q3["question_id"], "A", ctx)
    assert graded3["is_correct"] is False
    assert graded3["streak"] == 0
    assert graded3["recommended_next_difficulty"] == "easy"


def test_save_study_note_progress_and_reset() -> None:
    ctx = FakeToolContext()
    q = generate_quiz_question("algorithms", "easy", ctx)
    grade_quiz_answer(q["question_id"], "B", ctx)

    note_res = save_study_note("algorithms", "Binary search requires a sorted array.", ctx)
    assert note_res["status"] == "success"
    assert note_res["total_notes_for_topic"] == 1

    summary = get_progress_summary(ctx)
    assert summary["status"] == "success"
    assert summary["total_answered"] == 1
    assert summary["total_correct"] == 1
    assert summary["overall_accuracy_pct"] == 100.0

    reset_err = reset_study_progress("invalid_scope", ctx)
    assert reset_err["status"] == "error"

    reset_ok = reset_study_progress("all", ctx)
    assert reset_ok["status"] == "success"
    assert ctx.state["user:streak"] == 0
    assert ctx.state["user:notes"] == {}
