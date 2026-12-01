# StudyFlow AI v1.4.1 - Smart Quiz regression fix

## Reproduced cause

`POST /api/quiz/start` returned `qlist[:info.count]` without verifying whether
`qlist` actually had `info.count` items. For a one-topic selection there was
usually only one banked MCQ, so the returned attempt contained a single
question. The frontend rendered all returned questions and immediately offered
Submit.

## New behavior

- Backend requires `len(eligible_question_bank) >= requested_count` **before**
  it creates an attempt. The API either returns exactly N distinct questions
  or replies with HTTP 422, including requested and available counts.
- Demo receives three additional manually curated synthetic MCQs per DM/RS
  topic, for a total of four per topic. The original one-per-topic questions,
  prior attempts and history are untouched.
- New demo bank installation is idempotent and restricted to the demo user.
- Private students with limited eligible material receive an explicit
  unavailable-count warning, not low-quality duplicated or invented quizzes.
- The frontend displays one question per step, progress, Previous, Next, and
  Submit only on the final question; draft answers persist through the existing
  API.

## Backend API contract

`POST /api/quiz/start`:

```json
{"subject_id":"...","topic_ids":[],"mode":"practice","format":"single_choice","count":20}
```

Successful `200` response has `requested_count=20`, `actual_count=20` and
exactly 20 distinct `questions` with hidden solutions.

When only four eligible questions exist for the selected topic, the API returns
`422`, e.g. `You requested 20 questions, but only 4 ... are available`.
It does not insert a partial quiz attempt.

## Regression coverage

- 3 and 20 question requests for both Data Mining and Recommender Systems.
- 3-question selection from a single demo topic.
- 20-question selection from a single topic rejected with accurate count.
- Private new account: insufficient source evidence rejected without storing a
  new attempt, while a valid 3-topic selection returns three questions.
- Idempotent demo seed upgrade preserves an existing attempt.
- 20 answers submit and grade correctly; solutions hidden before submission.
- Offline JSX parser/transpiler and component render logic for 3 and 20 steps.

**Scope note:** No LLM-generated questions are invented from sparse source
content. Larger quizzes for personal accounts require sufficient distinct,
validated source-supported questions or a future teacher-authored question bank.
