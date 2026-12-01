# StudyFlow AI v1.4.1 - Integrated Academic Intelligence + Smart Quiz Fix

**Primary story:** Register -> add subjects and materials -> quiz -> understand weak topics and attention signals -> get content/hybrid resources -> plan study time -> log activity -> observe progress. Both CMPE 255 Data Mining and CMPE 256 Recommender Systems contribute to the same user journey.

**Smart Quiz fix in v1.4.1:** Quiz generation now requires exactly the number of distinct questions chosen, rather than silently starting a smaller quiz. The demo DM and RS subjects have a larger, clearly labeled synthetic curated question bank. Smart Quiz displays one question at a time with Previous/Next controls and Submit only on the final question. If a private student's materials support fewer questions, the API explains the actual available count and how to proceed rather than inventing questions. See `UPGRADE_TO_v1_4_1.txt`.

**New in v1.4.0 (relative to v1.3.0):** Live `GET /api/intelligence/summary` combines the shared Learning Profile, graded weaknesses, study behavior, explainable risk flags, personalized resources, next best actions, capacity and recent progress. `GET /api/recommendations` now adds conditional SVD collaborative ranking on actual same-catalog interaction histories and cold-start TF-IDF fallback. Recommendation impressions are stored via `POST /api/recommendations/exposures`. Learning Journey shows the joined intelligence story. New academic notebooks execute reproducible CMPE 255/256 experiments with honestly reported synthetic results and a real OULAD loader for later evaluation. Missing v1.3 synthetic CSVs were restored in this cumulative ZIP.

**Run locally:** `START_STUDYFLOW_DEBUG.cmd` (Windows), then open `http://127.0.0.1:5173/`. No paid providers are required. Use the original demo login or register a fresh local test user.

**Safe upgrade:** Stop both terminals, back up your existing project, MERGE this ZIP's `StudyFlow_AI_Zero_Cost` contents over existing code. **Preserve existing `data/`, `.venv/`, `frontend/node_modules/` and `.env`**. Do not delete the old folder or overwrite the SQLite file. The included `synthetic/data/*.csv` files are static fictional seed datasets, not your private SQLite data.

**Documentation:** `docs/ACADEMIC_INTELLIGENCE_ARCHITECTURE_v1_4.md`, `docs/END_TO_END_DEMO_SCRIPT_v1_4.md`, `academic/README.md`, and the two runnable Jupyter notebooks.

**What is not claimed:** The app does NOT apply an OULAD-trained risk probability to the live student. Actual OULAD CSVs were not present in the build runtime, so OULAD metrics were not executed; all bundled evaluation results are labeled synthetic. The observed progress display is descriptive, not causal. The v1.4 frontend JSX is parsed and smoke-tested, but a full Windows browser / Vite production build still requires local verification.

---

# StudyFlow AI v1.3.0 - Package 1

This cumulative release preserves the v1.2.3 Dashboard/navigation code and adds the approved My Subjects document/topic/assignment workflows and a shared rule-based Learning Profile. See `UPGRADE_TO_v1_3_0.txt` and `docs/PACKAGE_1_v1_3_0_IMPLEMENTATION.md`. Existing student data must be preserved.

**Update v1.2.3:** Browser Back/Forward navigation, stale-overlay cleanup and subject-URL synchronization fixes. See `docs/DASHBOARD_BROWSER_NAVIGATION_FIX_v1_2_3.md`.

# StudyFlow AI - Dashboard Screen 1 Update (v1.2)

**This build implements the approved Dashboard API Contract v1.1 and Screen 1 UI.** The other seven feature screens remain in their prior v1.1 state pending individual approval. This is a free, local-first prototype, not a production-hosted service.

**How to upgrade without losing your work**

1. Close the old Backend and Frontend command windows completely.
2. Keep your existing `StudyFlow_AI_Zero_Cost` directory and **do not remove its `data` folder**.
3. Extract the ZIP to the *parent directory* of `StudyFlow_AI_Zero_Cost` and overwrite the matching code files.
4. Double-click `run_windows.bat`. It creates a one-time SQLite-consistent backup at `data/backups/studyflow_before_dashboard_v1_2.sqlite3` before the schema upgrade.
5. Open `http://127.0.0.1:5173`, press **Ctrl+Shift+R**, then sign in.
6. Dashboard defaults to All Subjects; select a subject, use private Search, open any KPI, click deadlines/resources, and verify the Topics Practiced subject chooser.

**Testing performed:** 21 Python backend tests pass, including the 10 prior project tests; TypeScript's JSX parser reports zero syntax errors. **Browser-level validation with the installed React/Vite runtime was not possible here** because this environment could not reach npm (`EAI_AGAIN`); first Windows installation still requires an internet connection to obtain free npm dependencies. Please report any browser-console errors so they can be corrected before Screen 2 work.

**Data sources:** Student dashboard records are read from the authenticated account in SQLite. The demo account uses clearly labeled fictional records; real accounts start empty. OULAD and the 2021 Coursera catalog are *not* presented as current student histories. External Coursera imports remain deferred pending dataset-license and live-link verification.

**Scope limitations:** Guided revision start/complete APIs are present for the finalized Topics Practiced calculation, but the guided revision user flow in Ask StudyFlow will be designed and connected during Screen 6. Timer interval editing in the existing Study Planner retains v1.1 UI behavior until that screen's review; the Screen 1 API now accepts verified interval timestamps and idempotent manual entries. Existing records are preserved, and no paid service is required.

---

# StudyFlow AI - Zero-Cost Local Desktop Application

**Status:** Runnable local-first student learning prototype integrating the approved StudyFlow desktop UI, secure saved student records, source-grounded study tools and our original Data Mining and Recommender Systems research code.

**Cost:** No mandatory paid APIs, cloud accounts, database server, or commercial licenses. Initial installation requires internet access to download free Python and Node packages. This is **not** free always-on hosted production infrastructure. Your computer and electricity are not free.

**Important:** Every preloaded student, quiz, task, grade, note, resource and interaction is **fictional synthetic demonstration data**, not a real student outcome. Public Kaggle/OULAD data is not bundled, because the app works without it and original datasets have separate licenses. Data provenance appears in the app.


## Interaction repair update - v1.1

**If your UI was visible but tiles did nothing, use this fixed release.** We corrected navigation on KPIs, source links, recommended resource cards, planner actions, notes, and saved quiz drafts. See [`docs/UI_FIX_RELEASE_NOTES.md`](docs/UI_FIX_RELEASE_NOTES.md).

**Updating without losing your work:** Stop the two existing StudyFlow terminal windows. Back up your current `data/` folder if you have saved your own study material, then extract this ZIP over the existing `StudyFlow_AI_Zero_Cost` folder and allow **code files** to be overwritten. The ZIP deliberately excludes the SQLite database (`data/studyflow.sqlite3`) and uploaded private files (`data/private/`). Run `run_windows.bat` again, and use `Ctrl+Shift+R` in the browser if it displays the old page. Do not delete your existing data folder. If ports 8000 or 5173 are occupied by an old server, the new script will warn you.

**Quiz drafts:** Answer selections are now saved to a private draft table and can be resumed through Smart Quiz > Recent Quiz Results > Resume. Mock exam answers and source citations remain hidden until submission. **Timed mock exams are not yet implemented**; this release correctly labels them as Mock Exam rather than implying a countdown.

## 1. FAST START (Windows 11)

These are the tested project requirements, not paid subscriptions:

- Python **3.13** (or supported Python 3.11/3.12).
- Node.js **22** and npm (already installed on your Windows laptop according to our setup discussions).
- A browser such as Chrome or Edge.
- Internet **once**, to install free package dependencies. No internet needed for the basic functions after that.

**Step 1:** Extract the ZIP to a normal folder, such as `C:\Projects\StudyFlow_AI_Zero_Cost`. Do not run the application from inside ZIP.

**Step 2:** Double-click **`run_windows.bat`**. It creates a Python environment, installs dependencies, installs React/Vite, opens the backend and frontend in separate terminal windows, and opens the browser.

**Step 3:** Open `http://127.0.0.1:5173` if the browser does not open automatically. Keep both terminal windows open while using StudyFlow.

**Step 4:** On the login screen, click **Open StudyFlow demo**. The fictional demo account is `demo@studyflow.local` / `StudyFlowDemo123!`. Or select **Create a private account** to begin with an empty workspace. Do not upload sensitive/personal files to the shared fictional demo login.

**Step 5:** Try these student workflows:

1. Dashboard -> All Subjects and recommendations.
2. My Subjects -> Data Mining -> syllabus circular coverage and uploaded source notes.
3. Smart Quiz -> Practice -> answer -> Check Answer -> Submit -> Review, then Mock Exam.
4. Learning Journey -> six KPI tiles, saved answers and Mistake Notebook.
5. Study Planner -> Start timer or manually Log Time. Compare Plan / StudyFlow Estimate / Actual.
6. Ask StudyFlow -> ask `Explain Apriori support and confidence` -> click matching study-material link.
7. Algorithm Lab -> Model Experiments -> Apriori or PCA -> Recommender Systems -> Hybrid -> Learn & Practice.
8. Account & Settings -> Preview Email and save study preferences. Email is disabled by default.

### Manual Windows commands (if the BAT script cannot run)

Open **two** terminals in the extracted folder.

**Terminal 1 - API backend**

```bat
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 - React desktop frontend**

```bat
cd frontend
npm install
npm run dev
```

Browser: `http://127.0.0.1:5173`. API status: `http://127.0.0.1:8000/api/health`. API specification: `http://127.0.0.1:8000/docs`.

### Mac/Linux

```bash
bash run_mac_linux.sh
```

To run automated checks after setup:

```bash
.venv/bin/python -m pytest tests -q
.venv/bin/python synthetic/validate_demo_data.py
```

On Windows, use `.venv\Scripts\python.exe` instead of `.venv/bin/python`.

## 2. Approved screen coverage

| Screen | What is connected to persisted records |
| --- | --- |
| Dashboard | All Subjects default, attention, deadlines, curriculum/material coverage, recent performance, study time, learning-resource recommendations |
| My Subjects | Add subject/topic, upload PDF/PPTX/DOCX/Markdown/TXT, syllabus topic suggestions with confirmation, syllabus donut graph, roadmap and topic states |
| Smart Quiz | Practice and mock exam with source-supported MCQs, true/false, short-answer and coding-concept templates; answer checking, post-submit mock solutions, saved attempts, review links |
| Learning Journey | Six KPI tiles including Assignments, roadmap, Quiz History & Review, Mistake Notebook, mastery trend, study time |
| Study Planner | Weekly availability, time-fitting daily recommendations with reasons, task actions, timer, manual actual-time log, corrections with audit trail, Plan/Estimate/Actual, daily calendar and analytics |
| Ask StudyFlow | Subject-restricted source search, document selection, exact authorized sections, saved chats/notes, guided-revision prompt, optional local Ollama |
| Algorithm Lab | Python calculations from original CMPE 255/256 modules; Apriori, clustering, PCA, anomaly and classifier experiments; content, collaborative SVD, popularity, association and hybrid ranking; Learn & Practice |
| Account & Settings | Private accounts, study preferences, timezone, opt-in reminders, email preview, data export, account deletion, password change |

### Known boundaries - don't mistake them for completed work

- **Question quality:** Bundled synthetic MCQs are curated examples. New uploaded material has conservative deterministic question templates; **automatic robust LLM-generated quizzes are not guaranteed**. A validated multi-select bank is not bundled. Free-form short-answer and coding-concept responses receive **Needs Review**, not an invented score. No untrusted code execution sandbox is included.
- **Mastery:** Transparent initial rule (at least 6 graded responses across 2 attempts and >=80% correctness). This is a heuristic, **not psychometrically validated mastery**. No Bayesian Knowledge Tracing yet.
- **Source links:** PDF page links and rendered PDF versions preserve slide/page number. For PPTX visual fidelity, install free **LibreOffice** so it can create a PDF; without it, the app clearly provides extracted **text-only slide references**, not a faithful original slide visual. There is no OCR for scanned material.
- **AI:** FTS5 + local TF-IDF retrieval works without Ollama. Optional local Ollama generation may be slower on old hardware and must be checked against cited sources. Local neural embeddings are an optional upgrade, not required for the $0 base experience.
- **Recommendation studies:** OULAD and Coursera have **no shared verified student IDs**, so we never join them as if they had. Academic metrics computed on the included fictional interactions are for **software demonstration only**, not real student outcomes. Historical time estimates are provisional until comparable records exist.
- **Deployment:** Only bind to `127.0.0.1`; this isn't a production-hardened multi-host service. SQLite is appropriate for local use, not horizontally scaled SaaS. Backups and disaster recovery need independent management if you use real documents.
- **Reminders:** Preview never sends; email is off until opt-in. The worker performs a **dry run by default**. Sending requires explicit SMTP configuration and enabling the worker; the machine must be on for scheduled reminders. A free provider may impose usage limits. No push, Telegram, or SMS.
- **React installation:** This execution environment could not access npm registry, so React package installation and browser-side live integration were **not verified here**. Frontend JSX was syntax-checked using the TypeScript compiler; eight API acceptance tests were executed successfully. Your Windows machine should run `npm install` to obtain the open-source packages.

## 3. Folder map

```
StudyFlow_AI_Zero_Cost/
├── backend/                 # FastAPI auth, records, algorithms, document search, reminders
├── frontend/                # React 19 + Vite desktop UI and styling
├── synthetic/               # 15 related CSVs, 104 fictional notes, 60 resources, generator
├── legacy_research/         # Original CMPE255/CMPE256 modules, notebooks and R reference
├── tests/                   # End-to-end backend acceptance tests
├── docs/                    # Approved architecture, API/provenance decisions
├── data/private/            # Created locally; NEVER put real files in Git or submit ZIP
├── requirements.txt
├── run_windows.bat
└── run_mac_linux.sh
```

Your SQLite database is created on first run at `data/studyflow.sqlite3`. Existing project files **were not overwritten**. This archive is a new codebase with the old Python algorithm research preserved for reuse.

## 4. Zero-cost synthetic datasets and Kaggle/OULAD

Included dataset: `synthetic/`. This pack is reproducible and self-contained with **48 fictional students, 104 subject enrollments, 30 topics, 462 quiz attempts, 1,082 tasks, 1,660 time entries, 60 shared resources, 1,967 interactions**. The demo UI imports only U001's fictional learning records into a dedicated demo account; other synthetic records are used in aggregated Algorithm Lab experiments.

Regenerate and validate:

```bash
python synthetic/generate_demo_data.py
python synthetic/validate_demo_data.py
```

Official real historical option: [OULAD at UCI](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset). Attribution/license: CC BY 4.0. Optional independent resource catalog: [Coursera 2021 dataset on Kaggle](https://www.kaggle.com/datasets/khusheekapoor/coursera-courses-dataset-2021); confirm catalog license before reuse. Our preserved research notebooks have OULAD import examples. **The new student frontend does not automatically ingest or merge those real datasets**. That is intentionally distinct from the synthetic user account and is not a missing Kaggle download for normal operation.

## 5. Optional local AI - still $0 in software fees

1. Install the free Ollama runtime if you want generated explanations.
2. Run `ollama pull qwen3:1.7b` (model download is optional).
3. Start Ollama locally.
4. In Ask StudyFlow, select **Use optional local Ollama**. Otherwise, the retrieval-based tutor works without a language model.

This project does not send your uploaded files to paid APIs. Local Ollama is accessed only via `127.0.0.1:11434` on explicit user request.

## 6. Optional opt-in email reminders

By default, notifications are only visible **inside** StudyFlow and preview emails are never sent.

For a dry run:

```bash
python -m backend.reminder_worker
```

Actual sending requires a supported SMTP account you control, an explicit student opt-in in Account & Settings, `STUDYFLOW_ENABLE_EMAIL_SEND=1`, `STUDYFLOW_SMTP_HOST`, `STUDYFLOW_SMTP_PORT`, `STUDYFLOW_SMTP_USER`, `STUDYFLOW_SMTP_PASSWORD`, and executing `python -m backend.reminder_worker --send`. Use Windows Task Scheduler for recurrence. **Do not commit SMTP passwords to Git.** This project doesn't guarantee that any particular SMTP provider offers free sending.

## 7. Security and privacy

- Salted PBKDF2-SHA256 password storage; time-limited bearer sessions.
- Every private subject, quiz, source, task, chat and time record has an owner and is checked per request.
- Private document links last 3 minutes and require the source-granting login session to remain valid.
- Demo credentials are public **for fictional data only**. Create a private account for personal use.
- Original uploads are private local files. They are excluded from the distributed ZIP.
- Data exports contain academic JSON records but not password hashes or authentication tokens.
- Account deletion is irreversible locally. Backup copies, if any, must be managed separately.

Do not expose the service to your local network or the internet until a further security review (origin protections, abuse limiting, upload isolation, backups, reverse proxy, login recovery and production secrets management).

## 8. Troubleshooting

- **`py` not recognized:** Install Python and select the option to add it to PATH, then use `python` instead.
- **`npm` not recognized:** Install free Node.js 22 LTS and restart Terminal.
- **Cannot connect to backend:** Check that the FastAPI terminal is still running and `http://127.0.0.1:8000/api/health` loads.
- **Port 5173 or 8000 in use:** Close the previous StudyFlow terminals before relaunching.
- **PPTX says text-only:** Install free LibreOffice or use a PPT exported to searchable PDF.
- **No quiz questions for a new subject:** Add syllabus topics with descriptions and relevant source material, or start in the fictional demo account.
- **All Subjects shows historical overdue tasks:** Fictional sample data is dated in 2026; historical due dates remain true to source data rather than being silently moved to today.
- **Local Ollama unavailable:** Leave the optional checkbox off; retrieval, quizzes, planner, and dashboards still work.
- **Email is not delivered:** Preview is never delivery. Enable opt-in and configure/rerun the optional worker separately.

## 9. Tests

```bash
python -m pytest tests -q
```

Tests cover initial demo, empty accounts, account segregation, ownership of document sources, quiz answer hiding and final review, actual-time summation and correction, syllabus upload/confirmation, tutor citation integrity and live algorithm experiments. Integration checks are deliberately performed with temporary databases and do not edit saved student data.

---

**Academic provenance:** All bundled demo materials are fictional. We preserve the original CMPE 255 Data Mining and CMPE 256 Recommender Systems algorithms and notebooks. This is an educational prototype and not a deployment-ready service or proof of model performance on real human students.

## Dashboard Interaction Repair v1.2.2

This release fixes the Dashboard **Upload Material** workflow, including its All Subjects chooser. After selecting a subject, StudyFlow navigates to My Subjects and focuses the file input only after the destination data finishes loading. The application does not automatically open the operating system file chooser after asynchronous navigation; click **Choose File** (already focused), choose a file, select its type, and click **Upload and Process**. A progress label is visible while a document is being processed.

The same navigation repair covers the Study Timer and both study-time KPI links. Planner rendering now correctly joins action recommendations from `/api/planner/plan` to underlying tasks by `task_id` instead of assuming every recommendation contains `status`, `due_date`, or `planned_minutes`. Quiz Performance View Details now opens quiz history instead of topic mastery. The duplicate saved-quiz fetch on navigation was removed. Full audit: [`docs/DASHBOARD_INTERACTION_AUDIT_v1_2_2.md`](docs/DASHBOARD_INTERACTION_AUDIT_v1_2_2.md).

**Updating an existing installation:** close both terminal windows, back up your whole folder (especially `data/studyflow.sqlite3` and `data/private/`), and extract this cumulative ZIP over the same `StudyFlow_AI_Zero_Cost` folder. The ZIP contains no SQLite database or student uploads. Run `START_STUDYFLOW_DEBUG.cmd` after extraction. Use Ctrl+Shift+R in Chrome. A truly new extract will initialize a new demo database; it will not import a prior student account without the old database.

**Testing:** 21 original backend acceptance tests and a local browser interaction harness passed. The browser harness transpiles the project's React component and interacts with a live FastAPI backend but is **not an exact Vite/React 19 production build**; real Windows verification is still required.
