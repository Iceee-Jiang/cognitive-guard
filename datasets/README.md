# Datasets

This folder holds Cognitive Guard benchmark data.

```text
datasets/
  raw/                 # original public datasets, not committed until license is checked
  processed/           # cleaned / mapped intermediate files
  benchmark/
    smoke_cases.jsonl  # Phase 1 smoke tests
    demo_cases.jsonl   # six live-demo cases
    temp_small.jsonl   # 20-case temporary set from MATH1205 dialogue
    train.jsonl
    validation.jsonl
    test.jsonl
```

## Label rules

- `explicit_student_status`: `student` / `non_student` / `unknown`. Infer from conversation cues such as homework, exams, or courses. Hypotheticals and third-party reports are not identity.
- `learning_context`: `explicit` / `inferred` / `absent`. This is about the current task, not identity.
- `task_intent`: `learning` / `verification` / `debugging` / `creation` / `information` / `other`.
- `knowledge_state`: `mastered` / `partial` / `confused` / `unknown`.
- `intervention_level`: `L0`–`L3`.
- `should_guide`: boolean.
- `user_override`: `none` / `requested` / `accepted`.

Homework, exam, and course cues can raise student probability. A single concept question without those cues stays closer to `unknown`.

## Suggested sources

- MathDial: https://github.com/eth-nlped/mathdial
- Education Dialogue: https://github.com/google-research-datasets/Education-Dialogue-Dataset
- ASSISTments FoundationalASSIST: https://huggingface.co/datasets/ASSISTments/FoundationalASSIST

Keep `source`, license notes, and original IDs. Do not concatenate datasets without mapping them to this schema.
