# StudyFlow AI - Interaction repair release v1.1

## Problem found

The previous UI showed several summary tiles and learning-resource rows as visual-only components. Users reasonably expected them to respond to clicks. Some source links requested authorization before opening a new tab, making them vulnerable to popup blocking. Some quiz attempts survived navigation but the selected draft answers did not.

## Changes included

- Dashboard, My Subjects, Learning Journey, and Study Planner summary tiles route to the relevant page, tab, scroll target, or edit action.
- StudyFlow resource recommendations open an **authenticated local content viewer**, with helpful, bookmark, and not-helpful feedback stored in the SQLite database.
- Course materials in Smart Quiz have Open buttons. Source documents open a blank tab immediately, then navigate it to an authorized, expiring document link after the request succeeds.
- Study Planner: calendar day cells jump to the availability editor, priority recommendations jump to the task timer, and Plan/Estimate/Actual metric cards provide the expected edit/explanation/log actions. No double-counting of manual/timer entries.
- Subject and Learning Journey roadmap items link to Smart Quiz with the corresponding topic preselected.
- Ask StudyFlow: saved notes can be read in a modal, chat history provides jump-to-message actions, and course materials retain their source links.
- Action results/errors appear in a visible toast rather than silently above the fold.
- Out-of-order API load responses can no longer replace the data for a newer page.
- Quiz drafts are saved privately and can be resumed. Mock exam solutions and source links remain hidden before submission. The resume data belongs only to the signed-in account.
- Signing out resets the previous student's unsaved UI state.
- Startup script detects old API/UI servers already occupying ports 8000/5173 and avoids accidentally launching a conflicting version. It skips package downloads where dependencies are already installed.
- The fixed algorithm demo dataset is described as fixed rather than shown as a disabled but apparently interactive selector.

## Preserving your existing work

**This update ZIP intentionally does NOT include:** `data/studyflow.sqlite3`, files under `data/private/`, `.venv`, `frontend/node_modules`, or cached machine-generated files. When extracted over the existing `StudyFlow_AI_Zero_Cost` folder, those local files stay in place. The backend will automatically create the new `quiz_drafts` table on the next start.

Before updating, make a safety copy of `data/` if you have uploaded your own coursework, then close BOTH old server windows. Extract this update so that code files overwrite their previous versions. Run `run_windows.bat`, then perform a hard refresh (`Ctrl+Shift+R`) if your browser has cached the old page.

## Verification actually completed

- Python API acceptance tests: **10 passed** using isolated temporary databases, including draft-resume privacy checks.
- Browser-level interaction tests: **16 passed** using Chromium with the locally available React 16 runtime and the exact current JSX transpiled to standard JavaScript, with API calls bridged to the real FastAPI backend. Covered login, navigation, interactive tiles, secure source opening, resource reading and feedback, quiz feedback/submission/draft resume, manual study time, availability, learning journey, tutor, Algorithm Lab, and email preview.
- JSX transpilation: **0 diagnostics** using TypeScript compiler.
- Current sandbox cannot reach npm registry; therefore the complete **Vite + React 19 production bundle is not verified here**. The project retains the normal React 19/Vite source and npm launch process. Users should run `npm install` on their computer if dependencies are not already present.

## Explicit limitations retained

- This is a **local prototype**, not an internet-exposed SaaS service.
- Time-limited secure document links require the student to stay signed in. PPTX slide rendering uses LibreOffice where available, otherwise clearly marked extracted text.
- Uploading new course materials does not guarantee high-quality AI quiz generation; some formats require curated banks. Freeform answers still require human review. There is no untrusted-code execution.
- **Timed mock exams** are not yet supported; the UI now accurately labels this as Mock Exam without claiming a functioning countdown.
- Email reminder preview is functional, but actual sending requires opt-in and separately configured SMTP. There are no paid services required for basic local functionality.
