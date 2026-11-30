# StudyFlow AI | Screen 1 - Dashboard API Contract v1.1

**Status:** Approved by the user for Screen 1 implementation on November 29, 2026. See SCREEN_1_IMPLEMENTATION_AND_TESTS.md for implementation specifics and limitations.  
**Baseline:** `StudyFlow_AI_UI_Interaction_Fix_v1_1.zip`  
**Related artifacts:** `StudyFlow_Screen_1_Dashboard_Locked_Spec_v1.md`; `StudyFlow_Dashboard_Numbered_API_Map.png`  
**Scope:** Dashboard and only the shared APIs strictly needed for its clicks and calculated values. Desktop UI and all previously approved choices stay unchanged. No paid services.

## A. Approved decisions incorporated

1. **Global Search included in Screen 1:** search **only the authenticated student's** subjects, topics and uploaded document titles/authorized extracted text. No public-web search, Coursera search or cross-student records in this endpoint.
2. **Topics Practiced click while All Subjects selected:** display the **subject chooser in the UI** using `subject_filter` already returned by Dashboard. Choosing a subject opens its Learning Journey practiced-topics view. No new all-subject Journey endpoint.
3. **Four KPIs, exactly:** Latest Quiz; Study Time This Week; Topics Practiced; Suggested Study Time Today.
4. **Attention Needed:** due soon means today through **the next three local calendar dates**; overdue before today. No snooze or dismiss. Alerts disappear when their underlying issue is resolved.
5. **Next Best Actions:** top three, clear reasons, partial blocks for urgent tasks when capacity is insufficient; original task is not automatically completed.
6. **Panels:** Welcome/subject filter; Attention Needed; KPI row; Next Best Actions; Learning Trend; My Subjects; Upcoming Deadlines; Recommended Resources; Recent Activity; Quick Actions. Compact cards, normal desktop page scrolling.
7. **Data provenance:** saved per-student SQLite records; fictional demo clearly labeled; OULAD data never passed off as current student's progress; Coursera is a separate external catalog with license/link verification before use.

## B. API conventions and execution rules

- Local root `/api` (Vite development proxy to FastAPI). All private APIs require `Authorization: Bearer <token>`; **never accept `owner_id` from the browser**.
- `subject_id=all` or an ID **owned by** the authenticated student. Unknown/foreign IDs: `404 NOT_FOUND`. Dates are `YYYY-MM-DD`, UTC timestamps are ISO 8601 with `Z`, durations are integer minutes, percentages are numbers in `[0,100]` or `null`.
- When `subject_id=all`, only student-owned subjects contribute to the Dashboard. Subject filter **does not** reset daily capacity: today's recorded time across **all** subjects is subtracted.
- Initial load: **one** `GET /api/me` on session restoration, then **one** `GET /api/dashboard?subject_id=all`. Main Dashboard response includes all panels and subject dropdown. Search requests are sent only as the user types/commits a query, with debounce. No duplicate `GET /api/recommendations` on Dashboard load.
- Dashboard `GET` and search `GET` are read-only. A click that only navigates **never** automatically starts a quiz, creates a task, logs study time, or sends a tutor question.
- `status=review_needed` quiz attempts count as submitted *practice* but do **not** contribute to *Latest Quiz* or quiz-score graphs until fully graded. A finished guided revision session counts as practice, **not** proven mastery.
- All clickable items must have explicit `destination` metadata with a **stable record ID**. The client uses browser-refresh-safe routes; destination screen fetches that exact owned record.

## C. Main Dashboard read API (NEW RESPONSE SHAPE)

### Request

```http
GET /api/dashboard?subject_id=all
Authorization: Bearer <token>
```

### Response - internally consistent illustrative example

```json
{
  "meta": {
    "as_of": "2026-11-29T20:00:00Z",
    "timezone": "America/Los_Angeles",
    "selected_subject_id": "all",
    "is_demo": true
  },
  "subject_filter": [
    {"id":"sub_dm","name":"Data Mining"},
    {"id":"sub_rs","name":"Recommender Systems"}
  ],
  "kpis": {
    "latest_quiz": {
      "attempt_id":"quiz_21","subject_id":"sub_dm",
      "score_pct":80,"submitted_at":"2026-11-28T20:00:00Z",
      "destination":{"screen":"quiz-review","subject_id":"sub_dm","record_id":"quiz_21"}
    },
    "study_time_this_week": {
      "minutes":195,"week_start":"2026-11-23","week_end_exclusive":"2026-11-30"
    },
    "topics_practiced_this_week":{"count":3},
    "suggested_study_time_today": {
      "minutes":120,"daily_available_minutes":180,
      "spent_today_minutes":45,"remaining_capacity_minutes":135
    }
  },
  "attention_needed": [
    {"id":"task_2","kind":"due_soon","subject_id":"sub_dm",
     "title":"Complete Assignment 2","due_date":"2026-12-01",
     "why":"Due in 2 calendar days",
     "destination":{"screen":"study-planner","subject_id":"sub_dm","record_id":"task_2","tab":"tasks"}}
  ],
  "next_best_actions": [
    {"id":"action_task_2","kind":"assignment","subject_id":"sub_dm","task_id":"task_2",
     "title":"Work on Assignment 2","estimated_minutes":180,"recommended_block_minutes":45,
     "is_partial_block":true,"estimation_source":"task_plan_provisional",
     "why":"Due soon; 45-minute block fits today's remaining capacity",
     "destination":{"screen":"study-planner","subject_id":"sub_dm","record_id":"task_2","tab":"tasks"}},
    {"id":"action_revision_pca","kind":"revision","subject_id":"sub_dm","topic_id":"topic_pca",
     "title":"Revise PCA","estimated_minutes":50,"recommended_block_minutes":50,
     "is_partial_block":false,"estimation_source":"task_plan_provisional",
     "why":"Scheduled revision due today",
     "destination":{"screen":"ask-studyflow","subject_id":"sub_dm","record_id":"topic_pca"}},
    {"id":"action_quiz_rules","kind":"quiz","subject_id":"sub_dm","topic_id":"topic_rules",
     "title":"Practice Association Rules","estimated_minutes":25,"recommended_block_minutes":25,
     "is_partial_block":false,"estimation_source":"task_plan_provisional",
     "why":"Recent mistakes suggest additional practice",
     "destination":{"screen":"smart-quiz","subject_id":"sub_dm","record_id":"topic_rules"}}
  ],
  "learning_trend": {
    "quiz_points": [
      {"attempt_id":"quiz_20","submitted_at":"2026-11-24T20:00:00Z","score_pct":70},
      {"attempt_id":"quiz_21","submitted_at":"2026-11-28T20:00:00Z","score_pct":80}
    ],
    "study_time_points": [
      {"local_date":"2026-11-28","minutes":75},
      {"local_date":"2026-11-29","minutes":45}
    ]
  },
  "my_subjects": [
    {"id":"sub_dm","name":"Data Mining","topic_count":12,
     "material_count":5,"syllabus_coverage_pct":75,
     "destination":{"screen":"my-subjects","subject_id":"sub_dm","record_id":"sub_dm"}}
  ],
  "upcoming_deadlines": [
    {"task_id":"task_2","subject_id":"sub_dm","title":"Complete Assignment 2",
     "due_date":"2026-12-01","status":"in_progress",
     "destination":{"screen":"study-planner","subject_id":"sub_dm","record_id":"task_2","tab":"calendar"}}
  ],
  "recommended_resources": [
    {"id":"res_4","kind":"internal_resource","subject_id":"sub_dm",
     "title":"PCA Worked Example","estimated_minutes":20,
     "why":"Related to recent PCA mistakes","provenance":"synthetic",
     "destination":{"screen":"resource-reader","subject_id":"sub_dm","record_id":"res_4"}}
  ],
  "recent_activity": [
    {"id":"quiz_quiz_21","kind":"quiz_submitted","subject_id":"sub_dm",
     "record_id":"quiz_21","title":"Submitted PCA quiz","occurred_at":"2026-11-28T20:00:00Z",
     "destination":{"screen":"quiz-review","subject_id":"sub_dm","record_id":"quiz_21"}}
  ],
  "quick_actions":["upload","quiz","timer","tutor"]
}
```

**Sanity invariant:** `45+50+25 = suggested_study_time_today.minutes = 120 <= remaining_capacity_minutes = 135`; the unallocated 15 minutes remain free. Each returned block must be eligible and **all** returned blocks must be counted toward the KPI. If there are zero eligible blocks, suggested minutes = 0.

**Pagination/limits:** max 3 actions; 3 subjects; 5 deadlines; 3 resources; 5 activities; trend = latest 5 fully graded quizzes (chronologically rendered) + current local week daily actual-time points. `attention_needed` returns the highest-priority 5 and can expose an optional `total_count` for the notification bell without hiding resolved-state semantics.

**Empty state:** `latest_quiz=null`; other minutes/counts = 0, arrays empty, syllabus coverage `null` when no syllabus topics. No demo values for new accounts.

## D. Global Search - newly APPROVED

Search is available in the Dashboard header. Include subjects by title/code, topics by title/description, uploaded documents by title and authorized extracted text. Scope to authenticated owner and optional owned subject; **do not** return other students' content or raw filesystem paths. External Coursera catalog search is out of scope for this endpoint.

```http
GET /api/search?q=PCA&subject_id=all&limit=10
Authorization: Bearer <token>
```

```json
{
  "query":"PCA", "selected_subject_id":"all", "total":2,
  "results":[
    {"type":"topic","id":"topic_pca","title":"Principal Component Analysis",
     "subject_id":"sub_dm","subject_name":"Data Mining",
     "destination":{"screen":"my-subjects","subject_id":"sub_dm","record_id":"topic_pca","tab":"roadmap"}},
    {"type":"document","id":"doc_3","title":"Lecture 3 - PCA.pdf",
     "subject_id":"sub_dm","subject_name":"Data Mining","section_no":12,
     "snippet":"...principal components...",
     "destination":{"screen":"my-subjects","subject_id":"sub_dm","record_id":"doc_3","tab":"materials","section_no":12}}
  ]
}
```

- Query validation: trimmed length 2-100 characters; `limit` 1-20 (default 10), deterministic ranking/title fallback; debounce 250-350 ms with cancellation for stale responses. No search request on an empty field.
- Use parameterized SQLite title search and **owner-filtered FTS5** for extracted document text. A result's `section_no` must refer to an actual indexed section and must never be fabricated.
- Clicking a **private document** result calls the secure-link API (below), opens exact authorized slide/page in a new tab, and does not reveal a raw server file path.
- If a document is not fully processed, return only searchable metadata that is actually present; no invented text snippet.

## E. Numbered UI map: actions -> API -> processing

| # | UI area/control | Call on interaction | Backend processing / destination |
|---|---|---|---|
| 1 | Profile/header | `GET /api/me` once on restore | Authenticate; show name, timezone, demo label |
| 1 | All Subjects dropdown | `GET /api/dashboard?subject_id={all\|ownedId}` | Owner-filter all panels; available time remains global |
| 1 | Global Search input and result click | `GET /api/search?q=...&subject_id=...`; result opens owned detail or secure-link API | SQL title match + FTS5; never cross-owner |
| 1 | Notification bell | No call: use `attention_needed` already loaded | Scroll/focus alert panel; no snooze/dismiss |
| 1 | Profile settings / sign out | Navigate Settings (`GET /api/settings`); `POST /api/logout` | Auth/session operations only |
| 2 | Hero: Start Quick Quiz | Navigate builder -> `GET /api/subjects/{id}/topics`; `POST /api/quiz/start` only after explicit Start | Subject chooser when All Subjects; quiz question selection at start |
| 3 | Attention Needed item | Destination opens **exact task**: `GET /api/planner/tasks/{task_id}` (NEW) | Date rules + due revision rule; no alert mutation |
| 4 | Latest Quiz | `GET /api/quiz/attempts/{attempt_id}` | Most recent submitted fully graded attempt; opens preserved answers |
| 5 | Study Time This Week | `GET /api/planner/analytics?subject_id=...` | Student-local time aggregation; opens Time Analytics |
| 6 | Topics Practiced | If All Subjects: **client-side subject chooser** from `subject_filter`; after choice `GET /api/journey?subject_id={ownedId}` | Distinct `(subject_id,topic_id)` qualified activities; per-subject detail |
| 7 | Suggested Study Time Today | `GET /api/planner/plan?subject_id=...` | Subtract all-subject time spent today, allocate bounded blocks |
| 8 | Task Next Best Action | `GET /api/planner/tasks/{task_id}` (NEW) | Exact owned task, preserves partial recommendation and remaining work |
| 8 | Quiz / revision Next Best Action | Open builder/tutor with subject/topic, then corresponding destination GETs | No auto-start, no auto-tutor question |
| 8 | View Full Study Plan | `GET /api/planner/plan?subject_id=...` | Detailed schedule; no mutation |
| 9 | Learning Trend toggle | No network call: both chart arrays preloaded | Local chart view toggle |
| 9 | Chart View Details | Quiz: `GET /api/journey?subject_id={id}`; Time: `GET /api/planner/analytics?subject_id=...` | Historical view; single-subject Journey requires subject chooser for All |
| 10 | Subject card / View All / Add Subject | `GET /api/subjects/{id}/topics`, `GET /api/documents?subject_id=...`; creation only after explicit form submit | Owner-scoped topic/material read |
| 11 | Deadline item / View Calendar | Exact task `GET /api/planner/tasks/{task_id}`; Calendar `GET /api/planner/tasks?subject_id=...` | Date ordering, exact owned task |
| 12 | Resource open | Internal `GET /api/resources/{id}/content`; private document secure-link; external URL only after verified allowlist validation | TF-IDF/cosine+feedback ranking on Dashboard read; secure resource access |
| 12 | Resource Save / Helpful / Not Helpful | `POST /api/recommendations/{id}/feedback` | Save student feedback, re-rank on next Dashboard refresh |
| 13 | Recent Activity item | Quiz GET, exact task GET, time-entry details, private document secure-link, or `GET /api/revision-sessions/{id}` (NEW) | Owner-scoped original record, never generic list only |
| 14 | Four Quick Actions | Destination reads only; upload/quiz/timer/tutor mutation on explicit submit/save | No side effect on Dashboard navigation |
| 15 | Sidebar navigation | Destination screen's read APIs | No ML required merely to navigate |

**Refresh-safe navigation:** Persist selected subject, destination screen/tab and exact target record in the route (e.g. `/study-planner?subject_id=sub_dm&task_id=task_2&tab=tasks`). Browser back/forward and refresh must fetch and reauthorize the exact record. Do **not** put auth tokens in browser routes. If All Subjects is selected and a destination requires one subject, open the selector instead of guessing.

## F. Supporting endpoint samples

### F1. Exact task detail - NEW

```http
GET /api/planner/tasks/task_2
Authorization: Bearer <token>
```

```json
{"id":"task_2","subject_id":"sub_dm","topic_id":"topic_pca",
 "title":"Complete Assignment 2","status":"in_progress","due_date":"2026-12-01",
 "planned_minutes":180,"estimated_minutes":180,"actual_minutes":45,
 "task_type":"assignment"}
```

A click **never** changes task status. Explicit completion remains `PATCH /api/planner/tasks/{task_id}` from Study Planner, not Dashboard.

### F2. Quiz review and subject Journey - EXISTING ROUTES, TIGHTER CONTRACT

```http
GET /api/quiz/attempts/quiz_21
Authorization: Bearer <token>
```

```json
{"attempt":{"id":"quiz_21","status":"submitted","score_pct":80},
 "questions":[{"id":"q_3","selected":"B","correct":true,
 "explanation":"...","source":{"document_id":"doc_3","section_no":12}}]}
```

```http
GET /api/journey?subject_id=sub_dm
Authorization: Bearer <token>
```

```json
{"subject":{"id":"sub_dm","name":"Data Mining"},
 "topics":[{"id":"topic_pca","name":"PCA","practice_status":"practiced"}],
 "quiz_trend":[],"mistakes":[]}
```

When All Subjects is selected, the Topics Practiced card opens **a subject chooser only**, not `/api/journey?subject_id=all`. The all-subject aggregate stays visible on the KPI.

### F3. Plan and logged time - CORRECTED CAPACITY RULE

```http
GET /api/planner/plan?subject_id=sub_dm
Authorization: Bearer <token>
```

```json
{"daily_available_minutes":180,"spent_today_minutes":45,
 "remaining_capacity_minutes":135,"suggested_minutes":120,
 "suggestions":[
   {"task_id":"task_2","estimated_minutes":180,"recommended_block_minutes":45,
    "is_partial_block":true,"why":"Due in 2 days"},
   {"kind":"revision","topic_id":"topic_pca","recommended_block_minutes":50,
    "is_partial_block":false,"why":"Scheduled revision due today"},
   {"kind":"quiz","topic_id":"topic_rules","recommended_block_minutes":25,
    "is_partial_block":false,"why":"Recent mistakes"}
 ]}
```

The plan returns **all three allocated blocks**, totaling `45+50+25 = 120` minutes. The backend and Dashboard must use the **same scheduling function**; there must be no differences between its output and the KPI.

```http
POST /api/planner/tasks/task_2/entries
Authorization: Bearer <token>
Idempotency-Key: 40c90b5e-34f0-4c22-9fc4-5062c9f8ef05
Content-Type: application/json

{"entry_type":"manual","minutes":45,"occurred_on":"2026-11-29"}
```

```json
{"id":"time_43","task_id":"task_2","minutes":45,
 "entry_type":"manual","occurred_on":"2026-11-29"}
```

For timer entries, record actual `started_at`, `ended_at`, and validated duration; for manual records use an explicit student-local `occurred_on` date. In both cases, same idempotency key + same payload returns the original entry; reuse with a different payload returns `409 CONFLICT`. UI controls can edit entries through existing `PATCH /api/planner/entries/{id}` extended with validation and audit. Do **not** double-count timer duration and manual entry for the same session. Idempotency protects network retries; a second independent manual entry for the same task/day may still need a user-visible possible-duplicate warning and review, since a date-only manual entry cannot prove two sessions overlap. Never silently delete an entry.

### F4. Guided revision - NEW TRACKED RECORDS

```http
POST /api/revision-sessions
Authorization: Bearer <token>
Content-Type: application/json

{"subject_id":"sub_dm","topic_id":"topic_pca","planned_minutes":20}
```

```json
{"id":"rev_7","status":"in_progress","subject_id":"sub_dm",
 "topic_id":"topic_pca","started_at":"2026-11-29T19:00:00Z"}
```

```http
POST /api/revision-sessions/rev_7/complete
Authorization: Bearer <token>
Idempotency-Key: ae70a6ab-9e5a-4d73-910c-180aa1a5cfbf
Content-Type: application/json

{"actual_minutes":18}
```

```json
{"id":"rev_7","status":"completed","topic_id":"topic_pca",
 "completed_at":"2026-11-29T19:18:00Z","actual_minutes":18}
```

```http
GET /api/revision-sessions/rev_7
Authorization: Bearer <token>
```

```json
{"id":"rev_7","subject_id":"sub_dm","topic_id":"topic_pca",
 "status":"completed","actual_minutes":18}
```

Only explicit completion counts as a Topics Practiced event. **Study-time total only increases if actual minutes are saved as exactly one linked eligible time entry.** Completion must not create a duplicate time entry if the student already logged the same session. A started or abandoned revision does not count as practiced. No automatic mastery increase.

### F5. Private document and resource actions

```http
POST /api/documents/doc_3/secure-link?section=12
Authorization: Bearer <token>
```

```json
{"url":"/api/documents/doc_3/view?access=<short-lived-token>&section=12",
 "visual_pdf":true}
```

```http
GET /api/resources/res_4/content
Authorization: Bearer <token>
```

```json
{"id":"res_4","kind":"internal_resource","title":"PCA Worked Example",
 "text":"...","provenance":"synthetic"}
```

```http
POST /api/recommendations/res_4/feedback
Authorization: Bearer <token>
Content-Type: application/json

{"action":"helpful"}
```

```json
{"ok":true,"resource_id":"res_4","action":"helpful"}
```

External catalog records (`kind=external_course`) need a validated `url`, optional `last_checked_at`, and a provenance/license flag; open the validated original HTTPS page in a new tab, not `/content`. Avoid labeling a Coursera course as free unless independently verified. Add a catalog importer only after license and URL validation; never conflate Coursera and OULAD identity data.

### F6. Account/session/standard errors

```http
GET /api/me
Authorization: Bearer <token>
```
```json
{"id":"user_demo","name":"StudyFlow Demo","timezone":"America/Los_Angeles","is_demo":true}
```

For errors, use this standard body for **new or revised endpoints**:

```json
{"error":{"code":"NOT_FOUND","message":"Record not found or unavailable","request_id":"req_ab12"}}
```

| Status | Use |
|---|---|
| 400 | Malformed search parameters, with clear validation message |
| 401 | Unauthenticated/expired session |
| 404 | Missing or **foreign-owned** subject, task, quiz, document or revision session |
| 409 | Duplicate conflicting write, completed quiz resubmission, revision completion conflict |
| 422 | Semantically invalid input (duration, unsupported action, malformed date) |
| 500 | Unexpected server failure with no sensitive data exposed |

The current FastAPI v1.1 error shape is not fully consistent; standardization is a **planned change**, not an existing guarantee.

## G. Exact calculations and algorithms

| Dashboard item | Algorithm / invariant |
|---|---|
| Latest Quiz | `status=submitted AND score IS NOT NULL`, order `submitted_at DESC, id DESC`; hide partially graded results |
| Study Time This Week | Valid, non-duplicate timer/manual intervals attributed to student-local Monday 00:00 through next Monday; split cross-midnight timer intervals by local date, including daylight-saving transitions |
| Topics Practiced | `UNION DISTINCT (subject_id, topic_id)` from (1) submitted quiz's mapped question IDs even if unanswered, (2) completed `task_type=revision` tasks mapped to topic, (3) completed tracked revision sessions; use qualifying event's local-week timestamp |
| Suggested Study Time | `min(remaining_global_capacity, sum(allocated eligible blocks))`; `sum(blocks)` is the authoritative suggested minutes, never more than remaining capacity |
| Attention Needed | Incomplete tasks with `due_date < local_today` or `local_today <= due_date <= local_today+3 dates`; due revision obligations. No snooze/dismiss. One alert per underlying obligation |
| Next Best Actions | Deterministic priority: overdue -> due soon -> due scheduled revision -> repeated quiz mistakes -> syllabus gaps -> optional resources; stable tie-break by due date, saved priority and ID; no duplicate underlying task; allow partial block |
| Time estimation | Historical median of >=3 truly comparable completed tasks, else saved planned/estimated minutes labeled `task_plan_provisional`; never claim synthetic-derived accuracy for real students |
| Learning Trend | Latest five fully graded quiz attempts in date order; actual time aggregated per student-local day; no invented interpolation |
| Subjects/coverage | Count syllabus topics with uploaded, confirmed mapped material / total syllabus topics; `null` if no syllabus is established; this is not mastery |
| Resources | Owner-eligible catalog; TF-IDF + cosine similarity + topic feedback/weakness signals; subject-specific filtering applies to all signals; verified source type and URL |
| Recent Activity | Latest five real events by persisted timestamp: submitted quiz, completed task, logged study entry, uploaded document, finished guided revision; no fabricated progress |
| Search | Parameterized owner-joined subject/topic/document metadata search + SQLite FTS5 text; no public dataset student records or cross-owner results |

The **Dashboard GET must not train K-Means, DBSCAN, PCA, Isolation Forest, Random Forest, SVD, or run Ollama**. These remain in Algorithm Lab or separately evaluated workflows.

## H. Data model changes needed (non-destructive, not yet coded)

| Area | Required migration / contract |
|---|---|
| `guided_revision_sessions` (NEW) | Owner ID, subject ID, topic ID, started/completed timestamps, status, actual minutes; unique completion identity; optional linked time-entry ID |
| `time_entries` (EXTEND) | Timer `started_at`, `ended_at`, manual `occurred_on`, optional session association, idempotency protection; preserve existing rows and entries history |
| `tasks` / topics | Existing `topic_id` used for single-topic revision; no counting of unlinked revision tasks; preserve task IDs |
| Resource catalog | Distinguish internal, uploaded private document, external course; external URL and validation metadata; do not assume public dataset license permits redistribution |
| Navigation | Stable deep links for exact IDs, not only in-memory React state |
| Search | Build/reuse FTS5 with ownership joins; current `sections_fts` exists, but `/api/search` does not |

**Legacy data migration rule:** Existing `time_entries` contain only `minutes` and `occurred_at`. Preserve them; use that saved timestamp as a **legacy date attribution** and mark its provenance, but **do not fabricate historical start/end intervals**. Never purge user data. Back up the SQLite database and user uploads before migrations; add tested forward migration and repeat-run test.

## I. Screen 1 test checklist (must pass before moving to Screen 2)

1. First-time empty account is not populated with fictional data; demo account labeled and isolated.
2. Authenticated owner boundary: dashboard, search, subject IDs, task, revision, quiz and document access deny foreign records.
3. Exact four KPIs; latest fully graded quiz only; current student-local week/day; distinct topic union across three qualifying activity types.
4. Due soon exactly three local calendar dates ahead included; four ahead excluded; unresolved alerts survive refresh; no snooze/dismiss.
5. Recommended block total matches Suggested Study Time; global availability subtracts time spent in **other subjects**; zero capacity -> zero allocated blocks but alerts remain.
6. 180-minute urgent task with only 45 minutes available -> 45-minute block, no automatic completion, remaining task preserved.
7. Timer/manual records validated; cross-midnight and DST cases; no duplicate entries on retries; edits recalculate analytics and preserve audit log.
8. Search: relevant subject/topic/document hits, owner filtering, no raw paths, empty/no-results state, unsafe FTS query handling, valid exact slide/page links.
9. Topics Practiced All Subjects shows subject chooser; selecting subject opens the correct Journey; deep links survive browser refresh/back/forward.
10. Resource cards distinguish local content, private documents and external course links; helpful/save feedback persists and affects next ranking.
11. Recent Activity opens exact original record; missing/deleted records handled gracefully without leakage.
12. Every numbered dashboard tile/alert/chart action and all four quick actions have a working destination; loading/empty/error states are visible.
13. Migration preserves old accounts, quizzes, time entries, files and source links; repeat migration is safe; smoke test existing v1.1 API consumers.
14. API response JSON contract tests and actual browser tests pass; no fatal console errors; no paid services required.

## J. Change list vs original proposed contract

- **Approved** global private search and All Subjects Topics Practiced subject chooser.
- Normalized KPI field names to `latest_quiz`, `study_time_this_week`, `topics_practiced_this_week`, `suggested_study_time_today`.
- Corrected the main example's recommended block sum to equal `suggested_study_time_today.minutes`.
- Added exact-record `destination` structure and new `GET /api/planner/tasks/{id}`; removed reliance on a generic list for exact task navigation.
- Added guided revision start/complete/read API and non-destructive table plan.
- Added timer/manual actual-time attribution, overlap prevention, request idempotency and explicit legacy-data handling.
- Defined private/internal/external resource types, per-subject feedback isolation and verifiable URLs.
- Standardized owner validation, errors, loading/empty behavior and acceptance tests.
- No production code, schema or student data has been modified by this revision.

**Approval requested:** Accept the complete Screen 1 revised API contract above as the implementation baseline, without authorizing changes to other screens. Once approved, implementation/testing can begin for Dashboard and the shared persistence/API dependencies it needs.
