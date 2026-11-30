# Screen 1 Dashboard - Implemented API Contract v1.2

Approved baseline: StudyFlow Dashboard API Contract v1.1. Scope: Dashboard screen and shared API/storage dependencies required for its cards and click-throughs. No redesign of My Subjects, Smart Quiz, Learning Journey, Study Planner, Ask StudyFlow, Algorithm Lab, or Settings.

## Dashboard reads

- `GET /api/me` - authenticate account during session restoration.
- `GET /api/dashboard?subject_id=all|<ownedId>` - one read response for the four finalized KPIs and all dashboard panels: Alerts, Next Best Actions, Learning Trend, My Subjects, Deadlines, Resources, Activity, and Quick Actions. Old response fields are retained for compatibility with other screens pending their own contract reviews.
- `GET /api/search?q=...&subject_id=...&limit=10` - private owner-joined subject/topic/document metadata and FTS5 content lookup. No Coursera/external catalog or other students' documents included.

## Click-through reads

- `GET /api/quiz/attempts/{id}` - original saved attempt (no auto-start).
- `GET /api/planner/tasks/{id}` - exact owned task detail.
- `GET /api/planner/plan?subject_id=...` - same planner allocation function used to compute the Dashboard suggested time.
- `GET /api/planner/analytics?subject_id=...` - study-time history in the existing Planner screen.
- `GET /api/journey?subject_id=...` - subject-specific Learning Journey; Dashboard opens a chooser first when All Subjects is selected.
- `POST /api/documents/{id}/secure-link?section=n` - authorized private document link, opened in a new tab.
- `GET /api/resources/{id}/content` - owned internal resource view.
- `POST /api/recommendations/{id}/feedback` - explicit bookmark/helpful/not-helpful action.
- `GET /api/planner/entries/{id}` - exact saved time-entry detail.
- `GET /api/revision-sessions/{id}` - exact guided-revision detail.

## Supporting writes (shared dependencies)

- `POST /api/revision-sessions` - explicitly begin a tracked single-topic revision; start does not count as completed practice.
- `POST /api/revision-sessions/{id}/complete` - explicit completion; optional existing `time_entry_id` link ensures time isn't counted twice. Session completion is practice, not mastery.
- `POST /api/planner/tasks/{id}/entries` - accepts manual date or verified timer interval and optional `Idempotency-Key`; no fabricated historical timer intervals.
- `PATCH /api/planner/entries/{id}` - retains original legacy date and audit history if date is not explicitly changed.

## Calculation rules

1. Latest Quiz = most recent fully graded submitted attempt; review-needed attempts don't contribute to numeric scores.
2. Study Time This Week = qualifying actual entries in the student's Monday-Sunday local week, with midnight/DST interval allocation. Existing legacy entries use their saved timestamp for date attribution.
3. Topics Practiced = distinct `(subject_id,topic_id)` this week from submitted quiz question answers, completed revision tasks with mapped topics, and explicitly finished guided revision sessions.
4. Suggested Study Time Today = sum of allocated recommendation blocks, bounded by availability minus all-subject logged time today. Urgent assignments can receive partial blocks without being marked finished.
5. Attention Needed = unresolved overdue tasks and unfinished tasks due today or within 3 additional local calendar dates; no snooze or dismiss.
6. Search = owner-filtered data only, with stable record destinations and no raw local filesystem paths.
7. Resources = local demo catalog with TF-IDF/cosine/feedback. Coursera imports and external-link validation are not yet activated.

## Test results and honest limitations

- `PYTHONPATH=. pytest -q tests/test_end_to_end.py tests/test_dashboard_contract_v12.py` - **21 passed** in the build environment.
- React JSX parsed/transpiled without syntax diagnostics using the installed TypeScript compiler.
- **The Vite/React browser build was not run in this environment:** no installed Node packages and npm registry DNS resolution returned `EAI_AGAIN`.
- Full UI clicks must therefore be confirmed on the user's Windows machine before moving to Screen 2. Use the manual smoke checklist below.

## Windows smoke checklist

1. Log in with the demo account; All Subjects selected and four approved KPI titles visible.
2. Open subject filter and verify all four values and every panel update.
3. Click Attention Needed item and confirm exact task is selected in Study Planner.
4. Click Latest Quiz to open the saved attempt, not a new one.
5. Click Study Time to open Planner and Topics Practiced to see a subject chooser when All Subjects is selected.
6. Click Next Best Actions, learning trend tabs, subject cards, deadlines, and recent activity; inspect the destination record ID.
7. Search a subject, topic, and a phrase in an uploaded document; open document securely in a new tab.
8. Open, save, and rate a recommended internal resource. Refresh and verify feedback persistence.
9. Use all four Quick Actions; ensure no quiz/timer/tutor session is automatically submitted by navigation.
10. Sign into a separate empty account, verify no fictional data appears, and ensure the demo account's files cannot be opened.

## Preservation and migration

The ZIP contains no SQLite databases and no private document files. The launch script creates a one-time SQLite backup before migrations. New revision and idempotency tables and nullable time columns are added in place; existing rows are neither overwritten nor purged. The old frontend's non-Dashboard API responses remain in their established shapes, including the legacy Dashboard compatibility keys used by My Subjects.
