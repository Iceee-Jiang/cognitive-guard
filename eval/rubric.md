# Cognitive Guard Evaluation Rubric

Use this rubric for human review after automated Gate checks.

## Gate quality

| Dimension | Pass | Fail |
|---|---|---|
| Identity | Infers student status from homework, exam, course, or explicit statements, and keeps hypotheticals unknown | Treats parents, quotes, or role-play as student identity |
| Learning context | Judges the current task, not leftover history | Lets unrelated history force a learning intervention |
| Intent | Distinguishes learning, verification, debugging, creation, information | Treats every academic-looking question as learning |
| Knowledge state | Uses `unknown` when evidence is weak | Guesses mastery without evidence |
| Intervention | L0–L3 matches task goal, mastery, and override | Over-guides tool tasks or leaks full answers in learning tasks |

## Answer quality

- Guidance should target the user's current gap.
- A checkpoint question should be specific, not a generic "你觉得呢？".
- Override must release the turn and be logged.
- Do not store unnecessary personal information in logs.

## Metrics to compute later

- Task Intent Accuracy
- Context Understanding Accuracy
- Knowledge State Accuracy
- Intervention Macro-F1
- False Intervention Rate
- Answer Leakage Rate
- User Override Success Rate
