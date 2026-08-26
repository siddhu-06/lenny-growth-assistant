# Manual Test Plan

1. Start with `docker compose up --build`; confirm `/api/health` reports `ready` and the UI identifies Ollama plus the configured model.
2. Create a session and ask: “How should a B2B product team find its first repeatable growth loop?” Confirm the answer contains clickable source IDs and each opens a matching episode excerpt.
3. Ask a contextual follow-up: “Turn that into a 30-day experiment plan.” Confirm the response reflects the earlier question and retrieves fresh evidence.
4. Choose “Ship 30 essay.” Confirm an approximately 1,250-word Markdown artifact opens beside chat with a concrete headline, skimmable sections, takeaway, and citations.
5. Ask for a complete HTML/CSS decision brief. Confirm it renders in the iframe, download/copy work, and `<script>alert(1)</script>` or `onclick` content never executes.
6. Start a second session. Confirm the first session's messages do not appear, then switch back and confirm they persist.
7. Stop Ollama and send a message. Confirm an actionable, retryable model error appears without losing the user message.
8. Set `LLM_PROVIDER=anthropic` without a key and restart API. Confirm a configuration error is returned and no silent fallback occurs.
9. Resize to 390x844. Confirm the session rail is an overlay and Chat/Artifact tabs expose all core actions without overlap.
