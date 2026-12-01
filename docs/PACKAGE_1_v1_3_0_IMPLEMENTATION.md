# StudyFlow AI v1.3.0 - Package 1 implementation and verification

## Objective

This package is a cumulative upgrade of the approved v1.2.3 Windows-local application. It implements the core My Subjects workflows and establishes an owner-scoped Student Learning Profile shared with the next-best-action system. It does not replace approved Dashboard behavior or introduce paid APIs.

## Implemented behavior

1. **Syllabus topic review.** An uploaded syllabus produces pending topic suggestions. Students review each name, optionally edit it, then approve or reject it. Only approved suggestions create active topics. The app no longer uses the old bulk-confirm dialog. Superseded pending suggestions are rejected when a newer syllabus version is uploaded.
2. **Topic editing and historical retention.** Topic name, description, chapter and roadmap order can be edited. Delete removes a topic from the active roadmap but keeps its database record, source question references, completed quiz attempts and historical study entries. Archived topics are excluded from active recommendations, searches, assessments and coverage.
3. **Explicit document versions.** Upload New Version uses a stable owner-scoped document family. The materials list shows the latest version. Version History opens previous sources while retained. Historical citations to old versions remain possible until a user permanently deletes the entire document family.
4. **Permanent document deletion.** Delete requests confirmation in the UI. The authenticated API deletes all versions and their stored private files, indexed sections and temporary source links. The database preserves past quiz questions and attempts, although their deleted source citations become unavailable. A linked assignment task stays in the planner after its file is removed.
5. **Syllabus coverage.** Coverage is the percentage of confirmed, active topics mapped to sections of the latest existing versions of active learning materials. A topic covered by several files counts once. No quiz performance inference is made from this percentage.
6. **Automatic assignment tasks.** Uploading an assignment creates one linked task. A new version links to the SAME task and does not duplicate it. Deadline and estimated duration remain unknown until the student enters them. Internally, legacy SQLite `planned_minutes=0` means `needs_details=true`; that is not a suggested 0-minute session, and the planner excludes the unestimated task until configured.
7. **Shared Student Learning Profile.** `backend/learning_profile.py` aggregates graded topic answers, observed quiz performance, 28-day local-day study minutes, study consistency, assignment completion, overdue tasks and recommendation interactions. It explicitly distinguishes missing evidence from low performance. It exposes a *rule-based attention label*, never a trained OULAD risk probability.
8. **Next-best-action integration.** The existing planner now sources its graded topic-weakness counts from the same assessment aggregation used in the learning profile. Existing deadline, available-time and partial-session logic is preserved.

## New or updated API contracts

All URLs are prefixed with `/api`. All private routes require `Authorization: Bearer <token>`.

| Method | Path | Body / parameters | Key response |
|---|---|---|---|
| GET | `/subjects/{id}/overview` | None | `syllabus.coverage_pct`, `mapped_topics`, `confirmed_topics`, `learning_profile.academic_risk` |
| GET | `/learning-profile?subject_id={id or all}` | Owner-scoped filter | `topics`, `quiz`, `study`, `tasks`, `feedback`, `academic_risk` |
| PATCH | `/topics/{id}` | JSON fields: `name`, `chapter`, `description`, `sort_order` (optional) | `updated`, `changed_fields` |
| DELETE | `/topics/{id}` | None | `removed_from_roadmap=true`, `history_preserved=true` |
| PUT | `/subjects/{id}/topics/order` | `{"topic_ids":["id1","id2"]}` including every active topic once | Saved order |
| POST | `/topic-suggestions/{id}/review` | `{"action":"approve"|"reject","title":"edited name"}` | `decision`, optional new `topic_id` |
| POST | `/documents/upload` | multipart `subject_id`, `document_type`, `file` | `id`, `version`, `upload_kind`, optional `linked_task_id`, `needs_details` |
| GET | `/documents?subject_id={id}` | Query | Latest document of each family, `pending_topics`, `linked_task_id` |
| POST | `/documents/{id}/versions` | multipart `file` | New `id`, incremented `version`, same `document_group_id`, same assignment task |
| GET | `/documents/{id}/versions` | None | Versions descending, with individual source IDs |
| DELETE | `/documents/{id}` | None (UI confirmation required) | `deleted_versions`, `source_links_unavailable`, `historical_quizzes_preserved` |
| PATCH | `/planner/tasks/{id}` | `{"due_date":"YYYY-MM-DD","planned_minutes":90}` | `ok=true` |

### Example - Assignment upload response

```json
{
  "id":"document_uuid",
  "document_group_id":"family_uuid",
  "title":"Assignment2.md",
  "version":1,
  "upload_kind":"assignment",
  "linked_task_id":"task_uuid",
  "needs_details":true,
  "status":"processed"
}
```

A task without an estimate is shown as **Not set** in My Subjects and is not automatically inserted into the daily schedule. Set an estimated duration before expecting a study block.

### Example - Shared learning profile fields

```json
{
  "subject_id":"all",
  "method":"deterministic_learning_profile_v1",
  "source":"saved_studyflow_activity",
  "academic_risk":{
    "label":"insufficient_data",
    "method":"rule_based_not_model_probability",
    "reasons":["Not enough graded topic answers or overdue deadlines to assess risk."]
  },
  "quiz":{"graded_quiz_attempts":0,"average_score_pct":null,"graded_topic_answers":0,"incorrect_topic_answers":0},
  "topics":[]
}
```

## Migration and preservation

The migration runs at FastAPI startup, adding `topics.archived_at`, `topics.chapter`, `documents.document_group_id` and `documents.upload_kind`, backfilling document families and creating `assignment_document_tasks`. It does not drop or rewrite existing quizzes, tasks, users or time entries.

**Always back up the existing data directory before installing.** Do not delete `data/`, `.venv/`, `frontend/node_modules/`, or your personal `.env` files. The ZIP excludes those directories and personal files. To update, merge the ZIP's `StudyFlow_AI_Zero_Cost` folder into the existing folder and allow updated application files to replace existing code.

## Verification actually executed

- Python byte-compilation for backend Python files - passed.
- Backend tests: **29 passed** in isolated temporary databases. Includes 21 previously existing tests and 8 new My Subjects/profile/migration/end-to-end tests.
- JSX parsed with TypeScript's JSX parser - 0 parse errors.
- JSX transpiled to JS, loaded into a minimal React-compatible harness, and My Subjects populated/empty render smoke checks - passed.
- ZIP archive integrity and exclusions - checked during package creation.

**Not executed here:** a full Vite production build or real Windows/Chrome interaction run. The npm registry was unavailable (EAI_AGAIN), so no full browser claim is made. The user should run the Windows smoke checks below.

## Windows smoke-check checklist

1. Back up your project and close backend/frontend terminals.
2. Extract this ZIP over the existing code, preserving `data/`, `.venv/`, `frontend/node_modules/` and `.env`.
3. Start with `START_STUDYFLOW_DEBUG.cmd`. Open http://127.0.0.1:5173/ and hard refresh.
4. Open demo account and verify existing Dashboard, My Subjects, Smart Quiz, Study Planner and Back/Forward navigation.
5. In a new private account, add a subject, upload a `.md` syllabus with `# Week 1: Apriori` and `# Week 2: PCA`. Approve one edited topic and reject the other.
6. Upload lecture notes containing the exact approved topic name. Check the coverage donut updates.
7. Upload an assignment, verify it appears once in Assignments/Study Planner, set estimated time and due date, and check Next Best Actions.
8. Upload a new version of the assignment, verify no duplicate task; use Version History to open both versions.
9. Remove a topic and verify it disappears from the roadmap; open an older quiz attempt to check history remains.
10. Permanently delete a test document and verify its files and source links disappear without deleting prior quiz scores.

## Package 1 scope boundary

This release does **not** claim OULAD-trained academic risk inference, completed OULAD clustering evaluation, Apriori experimentation, validated SVD collaborative metrics, or live hybrid adaptation. Those belong to the approved Package 2 academic-intelligence implementation and its evaluation notebooks.

## Caveat for previously uploaded files

The v1.2.3 schema stored a file extension but not its upload category. Earlier files are retained and migrated without trying to invent their original category. Legacy files default to the lecture/material category unless their category is later explicitly tracked. Newly uploaded files retain the selected category.
