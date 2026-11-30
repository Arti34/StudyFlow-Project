# StudyFlow AI - Dashboard Interaction Audit v1.2.2

Release scope: Screen 1 Dashboard and the existing My Subjects upload/Study Planner destination components **only**. All other screens retain their approved visual design. No paid services, database reset, or migration introduced by this fix.

## Found and corrected

| Finding | Root cause | Repair |
|---|---|---|
| Upload Material appeared inactive | Fixed 160 ms scroll timer ran before My Subjects finished loading | Wait for the real destination render, highlight upload card, and focus the file input; retain All Subjects subject chooser |
| Upload seemed unresponsive after submitting | No visible processing feedback while text extraction works | Disable Upload and Process and show `Processing document...` while request runs; display server errors |
| Study Timer could fail to focus | Same fixed-timer race | Focus `timer-panel` after data load |
| Study Time and Suggested Study Time tiles didn't focus their targets reliably | Fixed 250 ms delay | Use post-load focus for `planned-actual` and `todays-tasks` |
| Study Planner could crash after Dashboard clicks | `/api/planner/plan` returns ranked actions containing `task_id`, not the full task's `status`, `due_date`, `planned_minutes` | Join recommendation to fetched tasks by `action.task_id`; show safe fallbacks for non-task recommendations |
| Quiz Performance View Details opened the wrong area | Reused Topics Practiced handler | Route to Quiz History & Review, showing a subject chooser for All Subjects |
| Latest Quiz could fetch the same attempt twice | Extra review fetch competed with async navigation | Use the route target after destination finishes loading |
| Resource Explore silently selected Data Mining when All Subjects active | Direct route bypassed subject-choice behavior | Use the approved subject chooser |

## Controls scanned

| Dashboard panel / control | Action | Verification |
|---|---|---|
| Subject dropdown | Filter by a subject, then All Subjects | Browser harness passed |
| Global Search | Search personal document and open personal topic | Browser harness passed |
| Topbar bell | Scroll Attention Needed | Browser harness passed |
| Attention Needed item | Navigate to exact task in Study Planner | Browser harness passed |
| Latest Quiz KPI | Show saved quiz attempt | Browser harness passed |
| Study Time This Week KPI | Focus Planned vs Actual in Planner | Browser harness passed |
| Topics Practiced KPI | Choose subject then Learning Journey | Browser harness passed |
| Suggested Study Time Today KPI | Focus Today's Tasks | Browser harness passed |
| Next Best Actions | Open relevant tutor activity | Browser harness passed |
| Learning Trend | Toggle Quiz/Study Time and open correct details | Browser harness passed |
| My Subjects | Open saved selected subject | Browser harness passed |
| Upcoming Deadlines | Navigate to exact task | Browser harness passed |
| Recommended Resources | Open reader, Save, Helpful, Not helpful | Browser harness passed |
| Recent Activity - upload | Obtain authorized private document link | Browser harness passed (link destination captured; external navigation policy in harness prevented displaying opened file) |
| Quick Action Upload Material | Choose subject, focus file and upload TXT | Browser harness passed with live API |
| Quick Action Take Quiz | Choose subject, open Smart Quiz | Browser harness passed |
| Quick Action Study Timer | Choose subject, focus Timer | Browser harness passed |
| Quick Action Ask StudyFlow | Choose subject, open Tutor | Browser harness passed |
| Add / Manage Subjects | Open My Subjects | Browser harness passed |

## Acceptance and limitations

- 21 backend tests passed (`PYTHONPATH=. python -m pytest tests/test_end_to_end.py tests/test_dashboard_contract_v12.py -q`).
- React JSX passed TypeScript parser/transpilation with zero diagnostics.
- Local Chromium testing used an offline-compatible React UI harness and a real FastAPI backend with a separate SQLite test database. The harness does not replace a build/run of the exact React 19/Vite dependency versions on Windows.
- An actual small TXT document was uploaded to the test database, then found via private search and opened using a temporary source-link token. No production student data was included in this ZIP.
- Large PDF/PPTX uploads may require additional processing time or memory. PPTX visual rendering still needs local LibreOffice. Syllabus extraction and document-version semantics are for Screen 2's detailed approval and review.
- Some advanced features on the other seven screens remain subject to their own screen-by-screen contract reviews. Their untouched controls are **not** certified by this Dashboard audit.
- The student's original database and `data/private/` directory must be kept during upgrade. Backup first.

## Windows verification checklist

1. Close both old terminal windows. Back up entire StudyFlow folder.
2. Extract ZIP over the current parent directory, replacing matching application files only. Do **not** delete `data`.
3. Run `START_STUDYFLOW_DEBUG.cmd` and wait until the backend health endpoint responds.
4. Refresh browser with Ctrl+Shift+R; sign in.
5. In Dashboard / All Subjects, click Upload Material; select subject; confirm the upload input is visible and outlined.
6. Select a small TXT/PDF, click Upload and Process; verify the new file appears under Your Study Materials.
7. Return to Dashboard and test all four KPIs, Search, Attention Needed, recommendations, resources, activity, and four Quick Actions.
8. Verify the Planner shows recommended tasks and the timer without a blank screen or JS crash.
9. If something fails, capture the exact action and last backend terminal error, and check the browser console (F12).
