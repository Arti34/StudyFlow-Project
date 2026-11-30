# StudyFlow AI v1.2.3 - Dashboard browser navigation repair

## Issue
When a student opened a workflow, pressed the browser Back button, and clicked another Dashboard control, the screen could become unresponsive or misdirected. The URL history and the React UI were not always synchronized; old resource/detail/subject chooser overlays could survive a Back navigation and intercept clicks.

## Changes
- On browser Back/Forward, restore the correct screen and subject from the current URL, discard stale overlays/search state, and reload records.
- On internal navigation, clear stale overlays and pending search, and store destination focus in the route so refresh works.
- When switching subjects, update the URL without adding a separate browser-history stop.
- Replace the hard-coded Attention Needed scroll timeout with a post-Dashboard-load focus action.
- Restore the destination focus on direct URL open and page refresh.
- Clear the protected deep-link URL on sign-out.

## Scope and safety
- Navigation behavior only; no backend, model, UI styling, or database schema changes.
- `data/studyflow.sqlite3` and `data/private` are **not bundled**. Preserve these from your current installation.
- The rest of the approved Dashboard design and the seven other screen designs are unchanged.

## Windows installation
1. Close the StudyFlow frontend and backend terminals.
2. Back up your current `StudyFlow_AI_Zero_Cost` folder, particularly `data`.
3. Extract the full v1.2.3 ZIP into the parent folder, replacing matching **application code files**. Do not delete your existing `data` folder.
4. Run `START_STUDYFLOW_DEBUG.cmd` and wait for backend readiness.
5. Open `http://127.0.0.1:5173/`, press Ctrl+Shift+R, and sign in.
6. From Dashboard: Upload Material -> browser Back -> Study Timer -> browser Back -> My Subjects -> browser Back -> Recommended Learning Resources. Confirm every new click responds without retyping the original URL.
7. Try browser Forward and a refresh on My Subjects. The selected subject should persist.

**Important:** A private PDF or PPT opens in a **new browser tab**. Return to the original StudyFlow tab or close the document tab; the Back button inside the document tab is not intended to navigate the StudyFlow application.

## Verification performed
- 21 FastAPI backend regression tests passed unchanged.
- JSX transpile/syntax check passed.
- Node route-state regression verified navigation, Back/Forward history, overlay cleanup, subject URL synchronization and focus persistence.
- A full Chromium browser test could not run because browser navigation is blocked by this environment's administrator policy. Windows React/Vite confirmation remains necessary.
