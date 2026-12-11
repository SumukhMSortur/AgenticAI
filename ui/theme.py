"""Shared styles for the guided learning flow and its supporting views."""

GLOBAL_CSS = """
<style>
:root {
    --ll-ink: #18243B;
    --ll-muted: #475569;
    --ll-accent: #3730A3;
    --ll-line: #D9DDEA;
    --ll-tint: #EDEEFF;
    --ll-radius: 0.75rem;
    --ll-space: 0.75rem;
}

[data-testid="stMainBlockContainer"] {
    max-width: 63rem;
    padding-top: 3rem;
    padding-bottom: 4rem;
}

h1, h2, h3 { letter-spacing: -0.025em; }
[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p {
    opacity: 1;
    color: var(--ll-muted) !important;
}

[data-testid="stFileUploaderDropzone"] {
    min-height: 7rem;
    border: 1px dashed #6860B8;
    border-radius: var(--ll-radius);
    background: var(--ll-tint);
}

.st-key-study_step [role="radiogroup"] {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
}

.st-key-study_step [role="radiogroup"] > label {
    min-height: 2.75rem;
    padding: 0.4rem var(--ll-space);
    border: 1px solid var(--ll-line);
    border-radius: var(--ll-radius);
    background: #FFFFFF;
}

.st-key-study_step label:has(input:checked) {
    border-color: var(--ll-accent);
    background: var(--ll-tint);
    font-weight: 700;
}

.st-key-study_step label:has(input:focus-visible),
[data-testid="stMain"] :is(button, a, summary):focus-visible {
    outline: 2px solid var(--ll-accent);
    outline-offset: 2px;
}

[data-testid="stChatMessage"] {
    border: 1px solid var(--ll-line);
    border-radius: var(--ll-radius);
}

[data-testid="stPopover"] button {
    background: #FFFFFF;
    border-radius: 1.25rem;
}

[data-testid="stChatMessage"] [data-testid="stText"],
[data-testid="stPopoverBody"] [data-testid="stText"] {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}

.ll-section {
    padding: var(--ll-space);
    background: #FFFFFF;
    border: 1px solid var(--ll-line);
    border-radius: var(--ll-radius);
}

.ll-section-title {
    color: var(--ll-ink);
    font-size: 1.25rem;
    font-weight: 700;
}

.ll-section-sub, .ll-eyebrow { color: var(--ll-muted); }
.ll-eyebrow { font-size: 0.82rem; font-weight: 650; }

.ll-status-row { display: flex; flex-wrap: wrap; gap: 0.4rem; }
.ll-status-chip {
    border: 1px solid var(--ll-line);
    border-radius: var(--ll-radius);
    padding: 0.25rem 0.5rem;
    color: var(--ll-muted);
}

@media (max-width: 640px) {
    [data-testid="stMainBlockContainer"] {
        padding-inline: 1rem;
        padding-top: 3.25rem;
    }
}
</style>
"""
