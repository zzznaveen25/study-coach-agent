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
   │  Reasoning Tier Model    │     │  Fast Low-Latency Model  │
   │  Explains concepts,      │     │  Adaptive quizzes,       │
   │  plans study path,       │     │  grading, difficulty     │
   │  saves & resets notes    │     │  adjustment & hints      │
   └──────────────────────────┘     └──────────────────────────┘
```

### Core Components (Assessment Criteria)
1. **Tool & Interface Design** ([`app/tools.py`](app/tools.py), [`app/server.py`](app/server.py)):
   - Typed ADK function tools with Pydantic `BaseModel` input/output validation, explicit `Args:`/`Returns:` docstrings, and structured `{status, ...}` responses.
   - FastAPI + ADK Web server entrypoint with `/health` probe.
2. **Context & Memory** ([`app/memory.py`](app/memory.py), [`app/agent.py`](app/agent.py)):
   - Scoped state (`user:` for cross-session mastery/notes/streaks; session state for active quiz context).
   - `PreloadMemoryTool` + `after_agent_callback` (`add_session_to_memory`) + `EventsCompactionConfig` for long sessions.
3. **Orchestration & Logic** ([`app/agent.py`](app/agent.py)):
   - Coordinator (`study_coach`) + two specialized sub-agents (`curriculum_planner`, `quiz_master`) with strategic model routing (`STUDY_COACH_PLANNER_MODEL` vs. `STUDY_COACH_FAST_MODEL`).
   - Human-in-the-loop (HITL) confirmation for destructive actions (`reset_study_progress` with `FunctionTool(..., require_confirmation=True)` and `ResumabilityConfig(is_resumable=True)`).
   - Input length and PII-redaction guardrails via `before_model_callback`.
4. **Observability & Tracing** ([`app/observability.py`](app/observability.py), [`evals/study_coach.evalset.json`](evals/study_coach.evalset.json)):
   - OpenTelemetry tracing (`ConsoleSpanExporter` / `OTLPSpanExporter`) + `structlog` JSON logging with automatic PII/secret redaction.
   - Automated `pytest` suite and ADK evalset.
5. **Infrastructure & CI/CD** ([`terraform/main.tf`](terraform/main.tf), [`Dockerfile`](Dockerfile), [`.github/workflows/ci.yml`](.github/workflows/ci.yml)):
   - Declarative **Terraform IaC** provisioning Cloud Run v2, least-privilege IAM, and **Google Cloud Secret Manager** (`secret_key_ref` injection).
   - GitHub Actions CI pipeline running `ruff`, `pytest`, `terraform validate`, and `docker build`.

---

## Quick Start (Local)

### 1. Prerequisites
- Python 3.11+
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/) (or a GCP project with Vertex AI enabled)

### 2. Install & Configure
```bash
python3 -m venv .venv
source .venv/bin/activate
.venv/bin/python -m pip install -e ".[dev]"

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

### 5. Deploy with Terraform & Secret Manager
```bash
cd terraform
terraform init
terraform apply \
  -var="project_id=your-gcp-project-id" \
  -var="container_image=us-central1-docker.pkg.dev/your-gcp-project-id/study-coach/study-coach-agent:latest"
```
Then populate the Secret Manager secret created by Terraform:
```bash
echo -n "your-gemini-api-key" | gcloud secrets versions add study-coach-agent-gemini-api-key --data-file=-
```
