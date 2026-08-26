# Lenny Growth Assistant

A grounded product-and-growth research workspace built from Lenny's Podcast transcripts. It answers questions with source evidence, turns research into a structured Ship 30 for 30 essay, and renders Markdown or HTML artifacts beside the conversation.

## Quick start

Prerequisites: Docker Desktop with at least 6 GB of free memory and 8 GB of disk space.

Windows PowerShell:

```powershell
.\scripts\start.ps1
```

macOS/Linux:

```bash
./scripts/start.sh
```

Both scripts create `.env` from the safe example when needed, then run Docker Compose. The equivalent manual commands are `cp .env.example .env` and `docker compose up --build`.

Open `http://localhost:8080`. The first run pulls `qwen2.5:3b`, creates the PostgreSQL schema, downloads the public transcript repository, and indexes a 20-episode evaluation set. To index the full archive later:

```bash
docker compose run --rm -e AUTO_INGEST_LIMIT=0 api python -m app.ingestion
```

The API is available at `http://localhost:8000`, interactive API documentation at `/docs`, and health details at `/api/health`.

## What is inside

- `frontend/`: React + TypeScript workspace with session history, model status, cited answers, source inspection, and a responsive artifact pane.
- `backend/`: FastAPI API, SQLAlchemy persistence, PostgreSQL full-text retrieval, transcript ingestion, Pi Coding Agent JSON-RPC integration, and structured logs.
- `docs/PRD.md`: discovery brief, scope, acceptance criteria, risks, and delivery plan.
- `docs/design.md`: information architecture, states, responsive rules, and accessibility decisions.
- `docs/architecture.md`: schema, APIs, retrieval, routing, security, and deployment topology.
- `agent-transcripts/`: sanitized development log, including failed attempts and corrections.

## Model configuration

The default path is local and keyless:

```env
LLM_PROVIDER=ollama
LLM_MODEL=qwen2.5:3b
OLLAMA_BASE_URL=http://ollama:11434
```

Pi is the agent harness for every provider. FastAPI supplies retrieved transcript evidence and prior conversation turns; Pi handles the model call through its JSON-RPC protocol. The selected provider and model are returned by `/api/config` and shown in the interface.

For Anthropic:

```env
LLM_PROVIDER=anthropic
LLM_MODEL=claude-sonnet-4-20250514
ANTHROPIC_API_KEY=sk-ant-...
```

For OpenAI:

```env
LLM_PROVIDER=openai
LLM_MODEL=gpt-5-mini
OPENAI_API_KEY=sk-...
```

Restart the API after changing provider settings. Missing cloud keys produce a structured `model_configuration_error`; they never silently downgrade to a different provider. Ollama connection failures return a retryable service error and leave the user's message persisted.

## Local development without Docker

Start PostgreSQL and Ollama, then install the Pi CLI and Python dependencies:

```bash
npm install -g --ignore-scripts @earendil-works/pi-coding-agent
ollama pull qwen2.5:3b
cd backend
python -m venv .venv
.venv/Scripts/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Set local hostnames in `.env`: PostgreSQL on `localhost`, Ollama at `http://localhost:11434`, and the transcript directory to a writable local path.

## Ingestion and grounding

`python -m app.ingestion` downloads or refreshes the configured Git ref, parses YAML frontmatter, creates overlapping paragraph-aware chunks, and upserts sources transactionally. Each chunk retains the episode, guest, source URL, repository path, and ordinal. Retrieval uses PostgreSQL `websearch_to_tsquery` and `ts_rank_cd`, deduplicates neighboring chunks, and returns the evidence bundle used by the agent. Answers are instructed to cite only supplied source IDs such as `[S1]`; the API validates citations and flags ungrounded output.

The default 20-episode set keeps first-run evaluation quick. `AUTO_INGEST_LIMIT=0` indexes the entire archive. Re-running ingestion updates changed transcripts by content hash and skips unchanged sources.

## Artifact security

Markdown is parsed and sanitized with DOMPurify. HTML is sanitized with scripts, forms, embeds, event handlers, and navigation primitives removed, then rendered in an iframe with an empty `sandbox` attribute. The frame has an opaque origin and cannot execute scripts, submit forms, open popups, or navigate the parent. Generated artifacts are still treated as untrusted and are never inserted directly into the application DOM.

## Tests

```bash
cd backend && pytest
cd frontend && npm test -- --run
cd frontend && npm run build
```

The backend suite covers chunking, retrieval fallback, skill routing, citation validation, session isolation, and API error contracts. The frontend suite covers artifact sanitization and rendering-mode selection. See `docs/manual-test-plan.md` for the evaluator flow.

## Troubleshooting

- **Docker engine unavailable:** start Docker Desktop and wait until `docker version` reports a server version.
- **Ollama model pull is slow:** run `docker compose logs -f ollama-bootstrap`; model layers are cached in `ollama-data`.
- **No grounded answer:** confirm `/api/health` reports a positive `chunk_count`, then run the full ingestion command above.
- **Cloud provider is unavailable:** verify the matching API key inside the `api` container with `docker compose config`; do not print secret values.
- **Pi process fails:** inspect structured API logs for `component=pi_rpc`; verify `pi --version` inside the API container.
- **Database reset:** `docker compose down -v` deletes local database, model, and transcript volumes. This is destructive and should only be used when a full reset is intended.

## Extending the system

Add a writing behavior as a versioned skill in `backend/app/skills`, register its intent in `SkillRouter`, and test its prompt contract independently. Add a retrieval strategy behind the `Retriever` protocol so orchestration and API contracts stay stable. For production, add migrations, authentication/authorization, rate limits, OpenTelemetry export, and an object store for large artifacts.

## Demo

The repository includes a two-to-three minute recording script in `docs/demo-script.md`. The actual video requires the candidate's camera and narration and is intentionally not fabricated by the application.
