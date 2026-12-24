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

- `explicit_student_status`: `student` / `non_student` / `unknown`. Use only explicit evidence.
- `learning_context`: `explicit` / `inferred` / `absent`. This is about the current task, not identity.
- `task_intent`: `learning` / `verification` / `debugging` / `creation` / `information` / `other`.
- `knowledge_state`: `mastered` / `partial` / `confused` / `unknown`.
- `intervention_level`: `L0`–`L3`.
- `should_guide`: boolean.
- `user_override`: `none` / `requested` / `accepted`.

Do not infer that someone is a student just because they asked a homework-style question.

## Suggested sources

- MathDial: https://github.com/eth-nlped/mathdial
- Education Dialogue: https://github.com/google-research-datasets/Education-Dialogue-Dataset
- ASSISTments FoundationalASSIST: https://huggingface.co/datasets/ASSISTments/FoundationalASSIST

Keep `source`, license notes, and original IDs. Do not concatenate datasets without mapping them to this schema.
