# StudyFlow AI - Zero-Cost Technical Blueprint

**Status:** Architecture specification only. Application implementation has not been changed.
**Design baseline:** desktop-only, 1636x1024-style fixed-rhythm layouts, navy sidebar, light workspace, thin charcoal card borders, restrained purple actions, green progress, amber alerts.
**Date:** November 29, 2026.

## 1. Objective and non-negotiables

- Produce a coherent student-facing application integrating Data Mining and Recommender Systems, not just an algorithm gallery.
- All initially required features must run locally with free and open-source dependencies, no paid external APIs and no mandatory cloud accounts.
- Student records and uploaded files are private; every access is authorized using the active identity.
- A student's quiz attempt, study session, source reference, or recommendation should have one persistent source of truth.
- Every visual metric must be calculated from saved records rather than independently hard-coded screen values.
- AI answers must distinguish verifiable uploaded-source evidence from optional general explanations.
- All academic algorithm quality claims require reproducible evaluations on held-out records, not only synthetic demonstrations.

## 2. Architecture decision records

| ADR | Decision | Why | Tradeoff |
|---|---|---|---|
| ADR-001 | React + Vite + Tailwind CSS frontend | Reproduces approved precise desktop mockups better than a heavily customized Streamlit application | Requires a JavaScript/TypeScript frontend; preserve/reuse existing Python algorithms |
| ADR-002 | FastAPI backend with service modules | Reuses existing Python algorithms and cleanly separates UI, ML, security, document processing | More structure than a single notebook/Streamlit script |
| ADR-003 | SQLite for local ACID data, FTS5 for lexical retrieval | Zero infrastructure and durable, searchable local records | Not a robust multi-host production architecture |
| ADR-004 | Local embedding model (all-MiniLM-L6-v2), locally cached vectors | No vector DB subscription and supports hybrid search | CPU indexing costs time, model download required once |
| ADR-005 | Optional Ollama qwen3:1.7b, deterministic/no-LLM fallback | Free local AI and works without a paid API | Can be slow on older CPU and may generate imperfect answers |
| ADR-006 | Original uploaded files + versioned browser-friendly PDF renditions | Stable page/slide citations and history | Conversion may fail; require status/error UI and LibreOffice dependency |
| ADR-007 | Local background job/Windows Task Scheduler for optional reminders | No paid scheduling service | Only runs while computer is on and configured; SMTP free-provider quotas apply |
| ADR-008 | Explicit local-prototype and production-deployment boundary | Honest $0 scope | Hosted multi-user service would require separate infrastructure assessment |

## 3. Logical component architecture

```mermaid
flowchart TB
  B[Desktop Browser - React + Tailwind] -->|JSON APIs| API[FastAPI - auth, validation, authorization]
  API --> APP[Student Services - subjects, quiz, planner, journey]
  API --> DOC[Document Pipeline - PDF / PPTX / indexing]
  API --> REC[Recommendation Services]
  API --> DM[Data Mining / Algorithm Lab]
  API --> RAG[Grounded AI Tutor / Quiz Drafting]
  APP --> DB[(SQLite transactional source of truth)]
  REC --> DB
  DM --> DB
  DOC --> DB
  DOC --> FILES[(Private per-user source files + versioned PDF)]
  RAG --> SEARCH[Hybrid Retrieval: SQLite FTS5 + local embeddings]
  SEARCH --> DB
  RAG --> LLM[Optional Ollama local model]
  WORKER[Local scheduled reminder worker] --> DB
  WORKER --> SMTP[Optional configured SMTP, off by default]
```

Security trust boundary: the browser is untrusted; FastAPI authenticates and checks ownership before every read, write, search, conversion, background job, and file/slide retrieval. Treat uploaded and retrieved text as untrusted data, not instructions. No arbitrary code execution by web users.

## 4. Domain model / key tables

### Identity and course structure
- `users(id, email, password_hash, created_at, timezone, status)` - Argon2id password hashes; no plaintext credentials.
- `subjects(id, owner_id, title, code, created_at)` - privately owned subject.
- `syllabus_versions(id, subject_id, file_version_id, processed_at)` - versioned syllabus.
- `topics(id, subject_id, title, syllabus_order, syllabus_version_id, status)` - approved syllabus roadmap.
- `topic_material_links(id, topic_id, document_version_id, section_id)` - topic-to-material coverage.

### Documents, source references and AI
- `documents(id, owner_id, subject_id, title, status)`.
- `document_versions(id, document_id, content_hash, original_path, pdf_path, version_number, created_at, parse_status)`.
- `document_sections(id, document_version_id, page_number, slide_number, text, extraction_quality)`.
- `source_citations(id, document_section_id, excerpt_start, excerpt_end, verification_status)`.
- `chat_threads(id, owner_id, subject_id, created_at)`; `chat_messages(id, thread_id, role, text, created_at)`; `chat_citations(message_id, source_citation_id)`.

### Quiz and learning history
- `questions(id, owner_id, subject_id, topic_id, type, prompt, grading_rubric, source_citation_id, version)`.
- `quiz_attempts(id, owner_id, subject_id, mode, started_at, submitted_at, score, status)`.
- `attempt_questions(id, attempt_id, question_snapshot, answer_key_snapshot, rubric_snapshot, source_citation_snapshot)`.
- `attempt_answers(id, attempt_question_id, submitted_answer, awarded_points, explanation_snapshot, review_status)`.
- `topic_assessment_events(id, owner_id, topic_id, attempt_id, assessed_at, evidence_type)`.

### Planner and recommendations
- `study_tasks(id, owner_id, subject_id, topic_id, title, type, due_at, planned_minutes, estimate_minutes, status, completed_at)`.
- `study_sessions(id, owner_id, task_id, start_at, end_at, actual_minutes, source, edited_at)`.
- `weekly_availability(owner_id, day_of_week, available_minutes)`.
- `resources(id, subject_id, topic_id, description, resource_url, license, source)`.
- `resource_interactions(id, owner_id, resource_id, action, occurred_at)`.
- `recommendation_runs(id, owner_id, algorithm_version, generated_at)`; `recommendation_items(run_id, resource_id, priority, reason, estimated_minutes)`.
- `notification_preferences(owner_id, email_opt_in, frequency, send_local_time, timezone, quiet_hours)`; `notification_deliveries(id, owner_id, reminder_type, scheduled_for, outcome, dedupe_key)`.

Use owner-bound foreign keys, unique constraints and DB transactions. Aggregate dashboards from saved events. Files should use opaque server-generated IDs, not paths from client requests.

## 5. Feature-to-service traceability

| UI screen | Main service / operation | Core data | Proof of correctness |
|---|---|---|---|
| Dashboard | /dashboard/summary and /actions/next | tasks, attempts, activities | All Subjects defaults; real totals; alerts open correct task |
| My Subjects | /subjects, /topics, /documents | subjects, topics, document versions | Adding a PPT updates materials but not old quiz scores; coverage stays circular |
| Smart Quiz | /quizzes/generate, /attempts, /attempts/{id}/submit | questions, attempts, answers | Mock exam answers concealed until submission; objective scoring exact |
| Learning Journey | /journey/{subject_id}, /attempts/{id}/review | progress events, attempts, sources | Six KPI cards including Assignments; history persists after retakes |
| Study Planner | /tasks, /sessions, /availability, /time-estimates | task time and activity | Manual time + timer summed once; edited entries update every chart |
| Ask StudyFlow | /chat, /retrieval/search, /documents/{id}/pages/{n} | chats, document sections | Every citation opens allowed matching source version |
| Algorithm Lab | /lab/run, /lab/evaluations | public benchmark data, synthetic demo | Model Experiments first, Learn & Practice second; metrics reproducible |
| Account & Settings | /me, /preferences, /notification-preview | accounts, preferences | Opt-in disabled initially; preview never sends email |

Routes above are proposed API route shapes, not implemented endpoints.

## 6. Real versus synthetic data

### Real educational source
OULAD from The Open University or UCI: CC BY 4.0; link https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset . Use for historical aggregated engagement, classification, clustering, EDA and anomaly experiments. Do not use future assessment results when claiming to predict risk at an earlier week. Train-test splits must respect student identity and/or chronological cutoff according to the task, and compare against majority-class/naive baselines. Avoid individual high-stakes inferences or demographic profiling.

### Course-catalog source
Coursera Courses Dataset 2021: https://www.kaggle.com/datasets/khusheekapoor/coursera-courses-dataset-2021 . Confirm its displayed license and fields at download time, and don't imply that historical OULAD students interacted with these courses. Check external URLs before linking.

### Synthetic records in companion bundle
The deterministic generator creates entirely fictional student enrollments, subject-specific Markdown notes, quiz attempts, scored answer selections, dated tasks, planned vs estimated vs actual minutes, availability, resource catalog and user-item interaction signals. Use to demonstrate UI, queries, security boundaries, reproducibility, and local recommender integration. Do NOT cite synthetic results as real educational gains or real-world model accuracy. Emails ending `@example.invalid` cannot receive messages and email opt-in is off.

## 7. ML & recommendation evaluation plan

| Technique | Dataset | Task | Baseline and evaluation |
|---|---|---|---|
| K-Means and DBSCAN | OULAD aggregated behavior | Compare engagement patterns | Silhouette where defined, cluster stability and human interpretation; no claim of ground-truth student type |
| PCA | OULAD numerical features | Visualize reduced-dimensional signals | Explained variance and reconstruction tradeoffs |
| Isolation Forest | OULAD activity logs | Identify unusual patterns | Inspect top anomalies manually; no unsupervised precision claims without labeled anomalies |
| Apriori | Synthetic study activity or OULAD event categories | Association rules for interpretable patterns | Support, confidence, lift; avoid causal conclusions |
| Random Forest / Gradient Boosting | OULAD labeled outcome | Retrospective early-warning experiment | Leakage-safe features, macro-F1, PR-AUC, calibration, subgroup checks |
| TF-IDF / cosine content ranking | Curated subject and resource catalog | Cold-start recommendation | Keyword baseline, relevance judgments, Precision@K and NDCG@K |
| Collaborative SVD | Real consented user interactions when enough exist | Interaction-based recommendation | Popularity baseline; time-split Recall@K and NDCG@K; cold-start coverage |
| Hybrid ranking | Resource data plus history | Next best resource/action | Ablation against content-only, popularity-only, CF-only and rule-based variants |
| Study-time estimator | Historical task time logs | Predicted completion duration | Median baseline versus regressors, MAE and interval coverage |
| Local RAG / quiz grounding | Authored demo docs and user uploads | Accurate citations and answers | Retrieval Recall@K, citation validity, groundedness test suite |

All algorithm results must state the input provenance and evaluation split; synthetic interactions are suitable for tests but not external performance claims.

## 8. Performance and reliability constraints

- Optimize for Windows 11 with a 16 GB RAM laptop and low-end/older GPU; use smaller batches and lazy-load models.
- Ollama qwen3:1.7b is optional; offer deterministic retrieval plus extractive summaries and a clear unavailable-state fallback when the model isn't running.
- Run model training, large PDF conversion and embedding indexing outside the request thread; show honest progress and failures.
- Reuse document hashes to avoid duplicate indexing and keep a versioned local search index.
- Back up SQLite safely, with original files and the schema version. Ensure recovery exercises succeed.
- Offline core workflows (subject creation, quiz review, study timer, algorithm results) must work after dependencies are installed, even if local Ollama is stopped.
- No external public access until authentication, authorization, deletion, secure-file handling and security tests pass.

## 9. Milestones and gates (not calendar estimates)

**Gate 0 - specification and data:** Approve tables, API interfaces, test fixtures, provenance labels and dependencies. Deliver source-controlled architecture decisions and sample data validation.

**Gate 1 - foundations:** React desktop shell, FastAPI, local SQLite migrations, per-user authorization, subjects and private file uploads. Gate test: one student cannot view another's source materials or histories.

**Gate 2 - learning backbone:** Versioned document processing, topic roadmap, Smart Quiz, saved full attempts, Quiz Review, source deep links. Gate test: a changed upload doesn't change prior quiz attempts.

**Gate 3 - planning and analytics:** Study timer, manual actual time, availability, tasks, history and six Learning Journey tiles. Gate test: every dashboard derives from consistent records; edits propagate correctly.

**Gate 4 - personalization:** Content-based recommender, synthetic and OULAD algorithm evaluation, feedback events, hybrid ranking, Model Experiments and Learn & Practice. Gate test: meaningful cold-start behavior and evaluation against baselines.

**Gate 5 - tutor and notifications:** Local hybrid retrieval, optional local LLM, grounded citations, opt-in reminder preview and optional independently scheduled email. Gate test: no evidence => no fabricated citation; preview never sends.

**Gate 6 - quality and submission:** Security tests, source attribution, performance on target laptop, demo account/fixtures, README, reproducibility, academic comparison notebooks, walkthrough script and video checklist.

Do not move to a new gate until the preceding gate's required checks are passing. The original application should remain untouched until implementation is explicitly approved.

## 10. Essential acceptance scenarios

1. Brand new user sees Add First Subject instead of fake results.
2. User A creates Data Mining, uploads sources, and User B cannot access URLs or search chunks belonging to A.
3. New syllabus topics appear in roadmap with `Not Assessed`; existing historical quiz scores stay unchanged.
4. Circular syllabus coverage equals number of topics with mapped processed materials divided by all active syllabus topics.
5. Mock Exam withholds correct answers, explanations and links until submission, including after page refresh.
6. Incorrect answers and clicked source locations still open the correct saved document version after a new upload.
7. A student logs 30 minutes by timer and 20 minutes manually for the same task; actual total is 50 minutes, not 80 or 30.
8. Correcting a study session updates planner, analytics and future estimates without erasing the original edit audit trail.
9. All Subjects dashboard and subject-specific views show consistent filtered values and retain selection during navigation.
10. A student with no interaction history receives content-based recommendations with an honest reason and no invented predictive score.
11. Local Ollama is stopped: source search, saved history, quizzes and planner still function; AI generation reports unavailable.
12. Email preview uses settings but sends nothing. Default opt-in is off. Reminder worker avoids duplicate sends and respects quiet hours.
13. Every data experiment exports a dataset provenance label, seed, split criteria, baseline and metrics; synthetic demo is never labeled measured student improvement.
14. Data deletion removes account-owned records and uploaded documents according to a documented retention procedure; deleted private document links fail authorization.

## 11. Cost baseline

**$0 mandatory recurring software services:** local React, Vite, Tailwind, Python, FastAPI, SQLite, FTS5, scikit-learn, plotting libraries, local embeddings, free local model, local scheduler and synthetic data.

**Not promised to be $0:** internet-facing hosting with uptime guarantees, always-on reminder delivery, high-volume transactional email, extra storage, hardware/electricity and any future cloud-service dependencies. AWS is not part of the strictly $0 baseline; add it only if an academic rubric explicitly requires a bounded experiment and after reviewing available free allowances and billing risks.

## 12. Immediate next action

Freeze this specification and use the synthetic demo pack to validate table relationships and cross-screen behavior. Then review existing backend modules for reuse (without modifying them yet), create a repository-level component interface plan and implementation/test checklist. Begin implementation only after explicit authorization.
