# Agent-Assisted Development Log

This sanitized log records how the coding agent interpreted, implemented, and verified the assignment. It intentionally excludes hidden reasoning, credentials, machine-specific tokens, and unrelated personal data.

## 2026-08-26 - Discovery and architecture

**Request:** Build the attached Forward Deployed Engineer assignment as a complete project and ask for keys only when required.

**Actions:** Extracted the complete DOCX text and embedded links; reviewed the transcript repository, Ship 30 guide, Pi RPC protocol, Pi custom-model configuration, and Anthropic Agent SDK overview. Chose Pi because its documented RPC interface works from a Python service and its provider configuration includes both Ollama and cloud APIs.

**Decision:** Keep application policy, retrieval, and persistence in FastAPI. Use stateless Pi subprocesses with database-backed conversation context. Use deterministic PostgreSQL FTS before introducing embedding infrastructure.

**Failure and correction:** The first DOCX renderer attempt could not create a temporary LibreOffice profile under sandbox permissions. Text and link extraction were completed through OOXML/python-docx instead, and the renderer issue was recorded rather than mistaken for a document-content failure.

## Verification record

**Automated verification:** Seven backend tests passed, covering chunking, routing, citation validation, retrieval, session isolation, and API persistence. Three frontend security tests passed. Ruff, ESLint, TypeScript compilation, the Vite production build, npm audit, and `docker compose config` completed cleanly.

**Real-data correction:** The first ingestion smoke test was blocked by sandboxed network access. It was rerun with explicit network permission against the public repository; two real episodes produced 194 stored chunks.

**Browser corrections:** Desktop QA exposed two issues that unit tests missed: hidden mobile icon controls were overridden by a later shared button rule, and the `127.0.0.1` development origin was absent from CORS. Both were fixed. Mobile QA then exposed timezone-less SQLite timestamps and first-message title generation after ORM autoflush; both were fixed and the title behavior was added to the API regression test.

**Artifact security:** A temporary HTML artifact containing a script and an inline event handler was rendered through the product. Browser inspection confirmed zero surviving script elements and zero inline handlers; the safe document content rendered correctly in the empty-sandbox iframe at 390x844.

**Environment limitation:** Docker Compose configuration validates, but the local Docker Desktop Linux engine did not become available for the final container run. Docker processes started, while the engine pipe remained unavailable. This is recorded as an environmental verification gap, not a passing runtime check.

Any secrets supplied for a local demo must remain in `.env`, which is ignored by Git.
