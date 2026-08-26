# Product Design

## Principles

The interface is a working research surface, not a marketing page. It favors scanability, evidence, and repeated action. The product name, current provider, session, corpus status, and artifact state are visible without competing with the conversation.

The visual language combines warm paper, dark ink, editorial red, and a restrained blue evidence accent. Borders and spacing create structure; cards are reserved for repeated session and source items. Typography stays compact in operational areas and opens up in the artifact reader.

## Information architecture

- **Left rail:** product identity, new-chat action, persistent session list, corpus status.
- **Center workspace:** session title, provider status, conversation, source citations, composer, and explicit artifact actions.
- **Right workspace:** rendered artifact, mode label, copy/download controls, and an empty state when no artifact exists.
- **Source drawer:** episode metadata, excerpt, and original source link.

## Key states

- First use offers three realistic prompts rather than instructional marketing copy.
- Sending keeps the user message visible, disables duplicate submission, and shows a compact retrieval/model progress row.
- Empty evidence becomes a normal assistant refusal with a suggestion to narrow the question.
- Model or database failure keeps the draft and displays an actionable retry message.
- Artifact generation automatically reveals the artifact pane but does not steal keyboard focus.
- Source inspection uses a dismissible drawer and returns focus to the invoking citation.

## Responsive behavior

At 1100px and above, the product uses three columns with adjustable-feeling but fixed responsive tracks. Between 760px and 1099px, the session rail collapses to an overlay. Below 760px, chat and artifact become two tabs; the composer stays reachable above the safe-area inset and no control relies on hover.

## Accessibility

- Semantic landmarks, ordered heading levels, labeled icon buttons, visible focus rings, and live status regions.
- Minimum 44px touch targets on compact layouts.
- Color is never the only provider, status, or citation signal.
- Reduced-motion preferences disable nonessential transitions.
- The artifact iframe has a descriptive title and remains outside the main document's tab order until content exists.

## Decisions

The artifact viewer is visually quieter than the chat so formatted output is readable, while citations use a distinct blue treatment to signal evidence. Provider selection is configuration-driven for operational predictability; the UI shows the current choice and links the evaluator to setup instructions instead of accepting secret keys in the browser.
