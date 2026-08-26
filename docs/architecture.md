# Architecture

## System overview

```text
Browser (React)
  | REST / JSON
FastAPI
  |-- Session service -------- PostgreSQL: sessions, messages, artifacts
  |-- Retriever -------------- PostgreSQL: sources, transcript chunks, FTS
  |-- Skill router ----------- grounded answer | Ship 30 | Markdown | HTML
  `-- Pi RPC gateway --------- Ollama (default) | Anthropic | OpenAI

Ingestion CLI -> GitHub transcript archive -> parse/chunk/hash -> PostgreSQL
```

FastAPI owns application policy and durability. Pi is a replaceable agent harness accessed through its documented newline-delimited JSON RPC mode. A fresh Pi process is used per request; conversation continuity comes from PostgreSQL, which makes sessions inspectable and avoids split-brain persistence.

## Database schema

- `chat_sessions`: UUID, title, user metadata JSON, provider/model snapshot, created/updated timestamps.
- `messages`: UUID, session FK, role, content, mode, citations JSON, latency, error code, created timestamp.
- `artifacts`: UUID, session/message FK, kind, title, content, created/updated timestamps.
- `transcript_sources`: UUID, stable slug, guest, title, publish date, YouTube URL, repository path, content hash, timestamps.
- `transcript_chunks`: UUID, source FK, ordinal, content, token estimate, created timestamp; GIN index over an English `to_tsvector` expression.

Foreign keys cascade from sessions to messages/artifacts and from sources to chunks. Source refreshes are transactional and content-hash aware.

## API surface

- `GET /api/health`: API readiness plus database, corpus, Pi, and configured model status.
- `GET /api/config`: safe provider/model and corpus configuration; never secrets.
- `POST /api/sessions`: create an independent session with optional user metadata.
- `GET /api/sessions`: recent sessions.
- `GET /api/sessions/{id}`: session, messages, citations, and artifacts.
- `DELETE /api/sessions/{id}`: delete one session and its dependent rows.
- `POST /api/sessions/{id}/messages`: persist question, retrieve, route, generate, validate, and persist response.
- `POST /api/knowledge/refresh`: authenticated corpus refresh when `ADMIN_TOKEN` is configured.

Errors use `{error: {code, message, retryable, request_id, details}}` with appropriate HTTP status codes.

## Ingestion and retrieval

The ingestion command downloads a pinned branch archive, rejects unsafe archive paths, parses each `episodes/*/transcript.md`, and normalizes YAML metadata. Paragraph-aware windows target roughly 1,200 characters with 180-character overlap. Each chunk carries its exact source and ordinal.

Retrieval applies `websearch_to_tsquery('english', query)` and ranks with `ts_rank_cd`. It fetches more candidates than needed, removes adjacent duplicates from the same episode, and returns at most the configured limit. SQLite tests use a deterministic token-overlap fallback through the same interface.

Evidence is formatted as immutable source blocks `[S1]` through `[S8]`. The agent may cite only those IDs. Post-generation validation drops unknown citations and exposes a `grounded` flag.

## Agent routing

`SkillRouter` is deterministic and inspectable:

- explicit essay language or `mode=ship30` selects `ship30-v1`;
- explicit HTML/CSS language or `mode=html` selects `html-artifact-v1`;
- document/checklist/brief language or `mode=markdown` selects `markdown-artifact-v1`;
- otherwise `grounded-answer-v1`.

Each skill owns its prompt contract and output shape. The Ship 30 skill encodes the guide's core principles: a clear reader/question, credible sourcing, an actionable/analytical/aspirational/anthropological angle, a headline that communicates who/what/why, a strong opening, skimmable atomic sections, clear-over-clever language, and a promise kept by a specific takeaway.

The model must return a small JSON envelope. The orchestrator parses defensively, falls back to plain text when necessary, validates citations, sanitizes artifact metadata, and persists the final records atomically.

## Provider toggle and failures

Provider/model are environment configuration, surfaced read-only to the UI. Ollama uses a project-scoped Pi `models.json` with its OpenAI-compatible endpoint. Anthropic and OpenAI use Pi's built-in providers. There is no silent fallback: switching providers changes where user and transcript data are sent, so failure is explicit.

Pi subprocesses have a wall-clock timeout and constrained working directory. Prompt bodies are not logged. Process exit code, duration, provider, model, request/session IDs, retrieval count, and parse/validation outcome are structured log fields.

## Artifact isolation

The client sanitizes Markdown-produced HTML and raw HTML with DOMPurify. It forbids scripts, forms, frames, objects, embeds, base/meta/link tags, inline event handlers, and dangerous URLs. The result is assigned to `srcDoc` of an iframe with `sandbox=""`, creating an opaque origin with no script, forms, popup, download, or parent-navigation permissions. Content Security Policy inside the document permits only inline style and data images.

This intentionally excludes interactive JavaScript artifacts. Supporting them safely would require a separate origin, a capability allowlist, CSP nonces, network mediation, and a message protocol.

## Deployment topology

Compose runs PostgreSQL, Ollama, a one-shot model bootstrap, the FastAPI/Pi container, and an Nginx-served frontend. Named volumes persist database rows, model layers, and downloaded transcripts. Production should use managed PostgreSQL, TLS, authenticated ingress, secret injection, migrations, request limits, and OpenTelemetry export.
