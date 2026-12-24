# Labeling Guide

See also `datasets/README.md` and `schemas/benchmark_case_schema.json`.

## Principles

1. Identity unknown is not the same as “no learning context”.
2. A learning context does not automatically mean strong intervention.
3. Every label needs evidence from history or the current message.
4. If unsure, use `unknown` or design a diagnostic question.
5. LLM suggestions are drafts. Gold labels need human review.

## Intervention defaults for Phase 1

- Debugging / translation / email polishing: usually L0
- Concept learning with weak mastery evidence: usually L2
- Repeated misconception: L3
- User already solved a similar step and asks for a new exercise: L1
- User asks whether their own idea, approach, code, or answer is feasible: at least L1
- Explicit override: L0 for that turn, and log the event
