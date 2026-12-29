"""Synthetic curriculum and adaptive quiz bank for the Study Coach Agent."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QuizQuestion:
    """A single synthetic quiz item."""

    question_id: str
    topic: str
    difficulty: str  # "easy" | "medium" | "hard"
    prompt: str
    options: list[str]
    correct_answer: str
    explanation: str


TOPICS: dict[str, dict[str, str]] = {
    "python_basics": {
        "title": "Python Fundamentals",
        "summary": "Data structures, functions, list comprehensions, and error handling.",
        "lesson": (
            "Key concepts: (1) Lists are mutable sequences while tuples are immutable. "
            "(2) Dictionaries map hashable keys to values in O(1) average lookup time. "
            "(3) Use try/except blocks to handle expected runtime errors cleanly."
        ),
    },
    "algorithms": {
        "title": "Algorithms & Complexity",
        "summary": "Big-O notation, binary search, recursion, and graph traversal.",
        "lesson": (
            "Key concepts: (1) Binary search runs in O(log n) on sorted arrays. "
            "(2) Breadth-First Search (BFS) uses a queue to find shortest unweighted paths. "
            "(3) Hash sets reduce membership checks from O(n) to O(1) average time."
        ),
    },
    "ai_agents": {
        "title": "AI Agent Design",
        "summary": "Tools, memory scopes, multi-agent orchestration, and observability.",
        "lesson": (
            "Key concepts: (1) Tools give agents deterministic actions and structured outputs. "
            "(2) Session state tracks short-term turn context; Memory Bank stores long-term facts. "
            "(3) Tracing with OpenTelemetry lets you inspect latency, tool calls, and errors."
        ),
    },
    "cloud_basics": {
        "title": "Cloud & Containers",
        "summary": "Containers, stateless services, CI/CD pipelines, and autoscaling.",
        "lesson": (
            "Key concepts: (1) Containers package code and dependencies for consistent runs. "
            "(2) Stateless services scale horizontally behind a load balancer. "
            "(3) CI/CD automates linting, unit tests, and container builds on every commit."
        ),
    },
}

QUESTION_BANK: list[QuizQuestion] = [
    # Python Fundamentals
    QuizQuestion(
        question_id="py_easy_1",
        topic="python_basics",
        difficulty="easy",
        prompt="Which built-in Python collection is immutable after creation?",
        options=["A) list", "B) dict", "C) tuple", "D) set"],
        correct_answer="C",
        explanation="Tuples are immutable sequences, whereas lists, dicts, and sets are mutable.",
    ),
    QuizQuestion(
        question_id="py_med_1",
        topic="python_basics",
        difficulty="medium",
        prompt="What is the average time complexity of looking up a key in a Python dict?",
        options=["A) O(1)", "B) O(log n)", "C) O(n)", "D) O(n log n)"],
        correct_answer="A",
        explanation="Python dictionaries use hash tables, providing O(1) average-case lookup.",
    ),
    QuizQuestion(
        question_id="py_hard_1",
        topic="python_basics",
        difficulty="hard",
        prompt="Why is using a mutable default argument like `def f(x=[]):` discouraged?",
        options=[
            "A) Python raises a SyntaxError",
            "B) The default list is shared across all calls that omit `x`",
            "C) It converts the list to a tuple",
            "D) It slows down garbage collection",
        ],
        correct_answer="B",
        explanation="Default arguments are evaluated once at function definition time, not per call.",
    ),
    # Algorithms & Complexity
    QuizQuestion(
        question_id="alg_easy_1",
        topic="algorithms",
        difficulty="easy",
        prompt="What precondition is required for binary search to work correctly?",
        options=[
            "A) The array must contain only positive numbers",
            "B) The array must be sorted",
            "C) The array length must be a power of 2",
            "D) The array must have no duplicates",
        ],
        correct_answer="B",
        explanation="Binary search relies on sorted order to discard half the search space each step.",
    ),
    QuizQuestion(
        question_id="alg_med_1",
        topic="algorithms",
        difficulty="medium",
        prompt="Which data structure is used by Breadth-First Search (BFS)?",
        options=["A) Stack", "B) Queue", "C) Priority Queue", "D) Binary Tree"],
        correct_answer="B",
        explanation="BFS explores nodes level by level using a FIFO queue.",
    ),
    QuizQuestion(
        question_id="alg_hard_1",
        topic="algorithms",
        difficulty="hard",
        prompt="What is the worst-case time complexity of Quicksort without randomized/median-of-three pivot?",
        options=["A) O(n)", "B) O(n log n)", "C) O(n^2)", "D) O(2^n)"],
        correct_answer="C",
        explanation="Repeatedly picking the smallest or largest element as pivot degrades Quicksort to O(n^2).",
    ),
    # AI Agent Design
    QuizQuestion(
        question_id="ag_easy_1",
        topic="ai_agents",
        difficulty="easy",
        prompt="Why do AI agents use function tools instead of relying solely on prompt text?",
        options=[
            "A) To perform deterministic actions and retrieve live/structured data",
            "B) To avoid writing unit tests",
            "C) To disable model reasoning",
            "D) To eliminate the need for system instructions",
        ],
        correct_answer="A",
        explanation="Tools ground the agent in deterministic computation, APIs, and structured state.",
    ),
    QuizQuestion(
        question_id="ag_med_1",
        topic="ai_agents",
        difficulty="medium",
        prompt="In ADK, which state prefix persists across different sessions for the same user?",
        options=["A) temp:", "B) session:", "C) user:", "D) local:"],
        correct_answer="C",
        explanation="The `user:` prefix scopes state to a user across sessions; `temp:` is single-invocation.",
    ),
    QuizQuestion(
        question_id="ag_hard_1",
        topic="ai_agents",
        difficulty="hard",
        prompt="What is the primary purpose of OpenTelemetry spans in an agentic workflow?",
        options=[
            "A) Encrypting user prompts",
            "B) Tracing end-to-end latency, model calls, and tool errors",
            "C) Increasing model temperature automatically",
            "D) Compressing Docker images",
        ],
        correct_answer="B",
        explanation="OTel spans capture structured timing and metadata across LLM and tool invocations.",
    ),
    # Cloud & Containers
    QuizQuestion(
        question_id="cld_easy_1",
        topic="cloud_basics",
        difficulty="easy",
        prompt="Why are stateless services easier to autoscale horizontally?",
        options=[
            "A) Any instance can handle any request without local session affinity",
            "B) They do not use memory",
            "C) They skip TLS termination",
            "D) They never need health checks",
        ],
        correct_answer="A",
        explanation="Stateless instances store shared state externally, so traffic can route to any replica.",
    ),
    QuizQuestion(
        question_id="cld_med_1",
        topic="cloud_basics",
        difficulty="medium",
        prompt="Which practice prevents accidentally leaking API keys in a public repository?",
        options=[
            "A) Putting keys in README.md",
            "B) Loading secrets from environment variables and gitignoring `.env`",
            "C) Hardcoding keys in `Dockerfile`",
            "D) Base64-encoding keys in Python files",
        ],
        correct_answer="B",
        explanation="Environment variables + `.gitignore` keep secrets out of source control.",
    ),
    QuizQuestion(
        question_id="cld_hard_1",
        topic="cloud_basics",
        difficulty="hard",
        prompt="What is the key benefit of running `ruff` and `pytest` in GitHub Actions CI?",
        options=[
            "A) Catching regressions and style/syntax errors automatically on every push",
            "B) Replacing production monitoring",
            "C) Eliminating the need for a Dockerfile",
            "D) Automatically increasing Cloud Run CPU limits",
        ],
        correct_answer="A",
        explanation="CI gates every change with fast, reproducible automated checks.",
    ),
]


def get_question_by_id(question_id: str) -> QuizQuestion | None:
    """Return a QuizQuestion by ID, or None if not found."""
    for question in QUESTION_BANK:
        if question.question_id == question_id:
            return question
    return None
