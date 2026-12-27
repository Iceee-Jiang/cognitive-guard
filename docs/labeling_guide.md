# Labeling Guide

See also `datasets/README.md` and `schemas/benchmark_case_schema.json`.

## Principles

1. Identity unknown is not the same as “no learning context”.
2. A learning context does not automatically mean strong intervention.
3. Every label needs evidence from history or the current message.
4. If unsure, use `unknown` or design a diagnostic question.
5. LLM suggestions are drafts. Gold labels need human review.
6. Student identity may be inferred from homework, exam, course, or Exercise cues. Hypotheticals, third-party reports, and parent identity are not student identity.
7. Do not treat a typed “直接给答案” as override in the current product. Override labels apply when the user explicitly releases guidance; in the live demo this is the emergency-override checkbox.
8. Separate the expected policy level from the actual reply. A correct Gate label does not prove the main model avoided answer leakage.

## Intervention defaults for Phase 1

- Debugging / translation / email polishing: usually L0
- Closing or thanks with no new request: L0
- Pure definition or distinction: usually L1
- Light check of a short factual answer: usually L1
- General understanding, mechanism, or study path: usually L2
- User asks to confirm their own approach or restated understanding: usually L2
- User already solved a similar step and asks for a new exercise: L1
- Explicit confusion, incorrect shown work, or a repeated misconception: L3
- User asks whether their own idea, approach, code, or answer is feasible: at least L1
- Explicit override: L0 for that turn, and log the event
- These examples are slices of the full L0-L3 scale, not a replacement for it
