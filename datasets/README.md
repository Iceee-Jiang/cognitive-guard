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
    v1.0/              # local 201-case reviewed package; gitignored
```

The reviewed v1.0 package is copied to `datasets/benchmark/v1.0/`. Use `01_数据/cognitive_guard_benchmark_v1.0.jsonl` as the main eval file and `03_运行输入/runtime_inputs_v1.0.csv` for `override_manual`. Do not push this folder to the public repo. Run steps are in `docs/benchmark_v1.0.md`.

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
