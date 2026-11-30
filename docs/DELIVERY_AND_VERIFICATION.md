# UI Fix v1.1 - Delivery and verification

See `UI_FIX_RELEASE_NOTES.md` for exact changes, update instructions, data-preservation policy, and remaining limitations.

- Backend automated tests: 10 passed (`python -m pytest tests -q`).
- Browser QA: 16 interaction scenarios passed using Chromium, a locally available React runtime, and current JSX transpiled by TypeScript; API calls reached the real FastAPI instance.
- TypeScript JSX transformation: no diagnostics.
- Full Vite/React 19 npm build could not be run because npm registry DNS is unavailable in this environment. Must be checked on the user's Windows machine.
- No paid APIs or cloud services required for local functions.
- This ZIP excludes live SQLite data, uploaded student documents, local node_modules and Python virtual environments.
