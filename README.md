# Study Coach Agent (Agents for Good)

An adaptive, multi-agent **Interactive Study & Quiz Coach** built with **Google ADK (Python)**, designed for learners to master technical and foundational subjects through personalized study plans, adaptive quizzes, and persistent progress tracking.

> **Note:** All curriculum content, question banks, and examples in this repository are 100% synthetic.

---

## Architecture

```
                     ┌──────────────────────────┐
                     │   study_coach (Root)     │
                     │   LlmAgent + Guardrails  │
                     │   PreloadMemoryTool      │
                     └────────────┬─────────────┘
                                  │ delegates via sub_agents
                 ┌────────────────┴────────────────┐
                 ▼                                 ▼
   ┌──────────────────────────┐     ┌──────────────────────────┐
   │    curriculum_planner    │     │       quiz_master        │
   │  Explains concepts,      │     │  Adaptive quizzes,       │
   │  plans study path,       │     │  grading, difficulty     │
   │  saves study notes       │     │  adjustment & hints      │
   └──────────────────────────┘     └──────────────────────────┘
```

### Core Components (Assessment Criteria)
1. **Tool & Interface Design** ([`app/tools.py`](app/tools.py), [`app/server.py`](app/server.py)):
   - Typed ADK function tools with `ToolContext`, input validation, and structured `{status, ...}` responses.
   - FastAPI + ADK Web / A2A-compatible server entrypoint.
2. **Context & Memory** ([`app/memory.py`](app/memory.py), [`app/agent.py`](app/agent.py)):
   - Scoped state (`user:` for cross-session mastery/notes/streaks; session state for active quiz context).
   - `PreloadMemoryTool` + `after_agent_callback` (`add_session_to_memory`) + `EventsCompactionConfig` for long sessions.
3. **Orchestration & Logic** ([`app/agent.py`](app/agent.py)):
   - Coordinator (`study_coach`) + two specialized sub-agents (`curriculum_planner`, `quiz_master`).
   - Input/output guardrails via `before_model_callback` and `after_model_callback`.
4. **Observability & Tracing** ([`app/observability.py`](app/observability.py), [`evals/study_coach.evalset.json`](evals/study_coach.evalset.json)):
   - OpenTelemetry tracing (`ConsoleSpanExporter` / `OTLPSpanExporter`) + `StudyCoachTelemetryPlugin` (`BasePlugin`) tracking run/tool latency and errors.
   - Automated `pytest` suite and ADK evalset.
5. **Infrastructure & CI/CD** ([`Dockerfile`](Dockerfile), [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`deploy/cloud_run.sh`](deploy/cloud_run.sh)):
   - Containerized Cloud Run deployment and GitHub Actions CI pipeline (`ruff` + `pytest`).

---

## Quick Start (Local)

### 1. Prerequisites
- Python 3.11+
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/) (or a GCP project with Vertex AI enabled)

### 2. Install & Configure
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
# Edit .env and set GEMINI_API_KEY=your-key-here
```

### 3. Run the Agent
```bash
# Option A: ADK Web UI (interactive chat + trace inspector)
adk web .

# Option B: ADK CLI
adk run app

# Option C: FastAPI server (port 8080)
uvicorn app.server:app --host 0.0.0.0 --port 8080
```

### 4. Run Tests & Linting
```bash
ruff check app tests
pytest -v
```

### 5. Deploy to Cloud Run
```bash
export GOOGLE_CLOUD_PROJECT="your-gcp-project-id"
export GOOGLE_CLOUD_REGION="us-central1"
./deploy/cloud_run.sh
```
