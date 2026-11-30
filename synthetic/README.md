# StudyFlow AI - Synthetic Demo Data Pack

This folder contains **100% fictional, reproducible, source-labeled demonstration records** built for the approved StudyFlow AI UI/UX and architecture.

**No Kaggle, OULAD, Coursera, student uploads, email credentials, or real student data is included.** `example.invalid` addresses are deliberately non-deliverable. All email opt-ins are disabled. Materials are short, original Markdown demonstration notes, **not** actual uploaded lecture PPTs or a real educational assessment bank.

## Files

- `generate_demo_data.py`: Standard-library-only deterministic generator (seed = 2562026).
- `validate_demo_data.py`: Standard-library-only referential integrity, ownership, scoring and privacy checks.
- `manifest.json`: Snapshot date, provenance notes and table row counts.
- `data/*.csv`: Fifteen normalized, linked tables.
- `docs/*.md`: Private, student-scoped sample notes, with explicit section headings.
- `resources/*.md`: Shared fictional, original demo learning resources.

## Regenerate / validate

From the pack directory:

```bash
python generate_demo_data.py
python validate_demo_data.py
```

On Windows use `py` instead of `python` if appropriate. No pip installs are required for generation or validation.

## Data relationships

- `students` one-to-many `enrollments` and `documents`.
- `subjects` one-to-many `syllabus_topics`, `questions`, `resources`.
- `documents` one-to-many `document_sections` containing exact topic anchors.
- `quiz_attempts` one-to-many `quiz_answers`, referencing existing questions, source documents, and sections belonging to the same student.
- `study_tasks` one-to-many `study_sessions`, with recorded time as positive minutes. Summary actual time is `SUM(study_sessions.actual_minutes)` per task.
- `students` one-to-many `resource_interactions` for enrolled subjects.
- `weekly_availability` has precisely seven rows per student, Monday=0 to Sunday=6.
- `notification_settings`: explicitly off for all demo accounts.

## Proposed screen use

| Screen | Relevant tables |
|---|---|
| Dashboard | subjects, enrollments, study_tasks, quiz_attempts |
| My Subjects | subjects, syllabus_topics, documents, document_sections |
| Smart Quiz | questions, quiz_attempts, quiz_answers |
| Learning Journey | quiz_attempts, quiz_answers, syllabus_topics, study_sessions |
| Study Planner | study_tasks, study_sessions, weekly_availability |
| Ask StudyFlow | documents, document_sections and Markdown demo notes |
| Algorithm Lab | syllabus_topics, resource_interactions, quiz_attempts (synthetic experiments only) |
| Account & Settings | students, notification_settings |

## What this pack does not establish

- It does **not** simulate truly representative education outcomes. Any correlations reflect the generator's fictional assumptions.
- It does **not** measure model success on real human behavior.
- It does **not** provide production authentication, actual private cloud file storage, verified PPT/PDF slide links, real emails, or a final database schema migration.
- Only import it into an explicitly labeled **demo environment**, not a real student's account.

## Real public dataset (download separately)

OULAD, official UCI source, CC BY 4.0, with attribution: https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset

For optional course-catalog resource recommendations, verify license and field names before downloading: https://www.kaggle.com/datasets/khusheekapoor/coursera-courses-dataset-2021

The source data are intentionally not joined across unrelated datasets or fictional IDs.
