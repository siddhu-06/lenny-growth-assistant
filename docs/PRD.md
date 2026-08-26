# Product Requirements Document

## Discovery brief

### User and problem

The primary user is a product manager or growth lead who needs to turn a broad operating question into a defensible decision, memo, or publishable point of view. Today, the useful advice is trapped across hundreds of long transcripts. Search can find mentions, but it does not synthesize competing perspectives, maintain the user's working context, or produce a reusable artifact with traceable evidence.

The assistant removes the research-to-draft gap. A user asks in ordinary language, inspects the exact episodes behind the answer, refines the question, and converts the grounded result into a document without leaving the workspace.

### Success metrics

- **Grounded completion rate:** at least 90% of supported evaluation questions return an answer with two or more valid transcript citations and no unknown citation IDs.
- **Time to useful artifact:** median time from a new session to a saved artifact under five minutes on the local evaluation stack.
- **Operational readiness:** a fresh evaluator reaches the first cited answer with one documented startup command and no source-code changes.

### Assumptions

- The transcript repository may be used for this educational evaluation; attribution remains visible on every source.
- One user identity supplied as lightweight metadata is enough for the take-home; production authentication is out of scope.
- The evaluator values inspectable grounding over maximal semantic recall, so PostgreSQL full-text retrieval is the default baseline.
- Local model quality varies. The product should expose its provider, preserve evidence, and say when it cannot support a claim rather than masking uncertainty.
- Generated artifacts are presentation output, not executable applications.

### Scope choices

Included: independent persistent sessions, cited multi-turn answers, source inspection, provider visibility, Ollama and cloud configuration, a versioned Ship 30 skill, Markdown/HTML artifacts, safe in-product rendering, refreshable ingestion, structured diagnostics, automated tests, and Docker Compose.

Intentionally excluded: multi-tenant authentication, collaborative editing, arbitrary web research, user-uploaded knowledge, image generation, transcript redistribution inside the Git repository, and JavaScript execution in artifacts. These add risk or distract from the core evaluation loop.

### Risks and trade-offs

- **Hallucination:** only retrieved evidence enters the answer prompt; citation IDs are validated after generation; empty retrieval yields a refusal.
- **Recall:** lexical search is predictable and cheap but misses conceptual synonyms. The retrieval interface permits a later embedding or reranking stage without changing API contracts.
- **Local quality:** a compact Ollama model improves evaluator setup but may be weaker at long synthesis. The same Pi harness can route to Anthropic or OpenAI when configured.
- **Latency:** model work is the critical path. Requests have explicit timeouts and the UI preserves pending/error states.
- **Cost:** local is the default. Cloud selection is explicit and provider/model are visible.
- **Data leakage:** transcript context and user messages go only to the selected provider. Logs contain IDs, durations, and counts, never prompt bodies or secrets.
- **Unsafe HTML:** generated markup is sanitized and rendered in a sandboxed opaque-origin iframe with no script capability.

## Product flows

### Ask and inspect

1. The user starts or resumes a session.
2. They ask a product or growth question.
3. The API persists the question, retrieves transcript chunks, and calls the selected Pi-backed model.
4. The answer appears with source chips. Selecting a source opens its episode, guest, excerpt, and original URL.
5. Follow-ups include recent session turns and fresh retrieval.

### Create an essay

1. The user chooses “Ship 30 essay” or asks for one in natural language.
2. The router selects the versioned Ship 30 skill.
3. The skill creates an approximately 1,250-word Markdown artifact with a clear headline, hook, progression, skimmable structure, takeaway, and transcript citations.
4. The artifact opens beside the chat and can be copied or downloaded.

### Create an artifact

1. The user asks for a memo, brief, checklist, or HTML/CSS page.
2. The router selects Markdown or HTML artifact mode.
3. The API separates the artifact from the conversational explanation and stores both.
4. The viewer sanitizes and renders it inside the product.

## Acceptance criteria

- A new session has a stable UUID and does not receive messages from another session.
- Session list, messages, model metadata, timestamps, user metadata, citations, and artifacts persist in PostgreSQL.
- Unsupported questions receive a clear “not supported by the available transcripts” response.
- Each cited ID maps to evidence returned with the response.
- The UI exposes local/cloud provider and model without implying a silent fallback.
- Markdown and HTML artifacts render beside chat on desktop and in a switchable pane on small screens.
- Sanitization removes scripts, inline handlers, forms, embeds, and navigation-capable elements.
- Health endpoints distinguish API, database, corpus, Ollama, and Pi status.
- Missing keys, database failures, model timeouts, and empty retrieval return structured, actionable errors.
- A fresh clone runs via `docker compose up --build` using documented defaults.

## Implementation plan

1. Establish storage, API contracts, health checks, and transcript ingestion.
2. Implement retrieval and evidence-bound agent prompts through Pi RPC.
3. Add explicit skill routing and artifact extraction.
4. Build the responsive research workspace and secure renderer.
5. Add failure-path tests, observability, container orchestration, and handoff material.
