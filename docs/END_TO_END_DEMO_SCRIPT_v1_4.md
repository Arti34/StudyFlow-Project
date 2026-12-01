# StudyFlow AI v1.4 - One complete demonstration story

**Target:** Show that CMPE 255 discovers learning patterns and CMPE 256 recommends next actions and resources, with meaningful feedback, rather than separate decorative algorithms. Use standard keyboard hyphens when presenting.

## Demo account and preparation

Start the backend/frontend using `START_STUDYFLOW_DEBUG.cmd` and visit `http://127.0.0.1:5173`. Open demo account `demo@studyflow.local` / `StudyFlowDemo123!` to explore fictional saved activity. For the complete cold-start story, create a new private local test account (e.g., `studyflow.demo@example.test`), or run the automated story test in `tests/test_academic_intelligence_v140.py`.

## Narrated journey (estimated timings are presentation structure, not execution promises)

| Step | Screen | Show | What to say / algorithm behind it |
|---|---|---|---|
| 1 | Login | Register a private student or open fictional demo | Every student's records are kept separately in SQLite |
| 2 | My Subjects | Add Data Mining subject and a topic; upload lecture/syllabus | Document parsing detects suggestions, student approves actual topics, coverage depends on materials |
| 3 | Smart Quiz | Create source-supported quiz, submit several answers | Graded quiz answers become **evidence** of topic strengths and weaknesses; unanswered/subjective items are not scored as mistakes |
| 4 | Learning Journey - intelligence card | View weak topics, rule-based attention flag, recent study history | CMPE 255 lesson: collect, clean and summarize behavior; never claim OULAD risk probability for incompatible student data |
| 5 | Learning Journey | Open recommended resource and observe why it was chosen | CMPE 256: TF-IDF/cosine match subject and weak topic; feedback adjusts rank; same-catalog SVD used only if sufficient genuine interactions |
| 6 | Dashboard | Next Best Actions display urgent revisions and assignment tasks | Interpretable ranking combines deadlines, graded errors, priority and student availability |
| 7 | Study Planner | Set daily availability, start revision timer or log actual study time | Plans never exceed available time and partial sessions keep tasks unfinished |
| 8 | Learning Journey | Revisit after logging and submitting later quiz | New saved activity changes recent study time, quiz trend, attention status and recommendation order; this is observation, not evidence of causality |
| 9 | Algorithm Lab + notebooks | Discuss K-Means, DBSCAN, PCA, Apriori, RF, SVD and hybrid metrics | Offline controlled studies use real data only if available; bundled numbers are **synthetic demonstration results** |

## Special notes to demonstrate truthfully

- In a new account, the resource list uses **content-based cold start**, not SVD. Hybrid SVD needs at least 4 real app users with at least 16 positive interactions with the shared resource catalog.
- On a new student with no quiz, show **insufficient data**, not poor proficiency.
- Four scored quizzes are needed before Learning Journey shows a latest-two-versus-previous-two comparison.
- The included synthetic holdout in `academic/results/synthetic/metrics.json` finds **popularity ahead of the tested hybrid** for NDCG@5. Explain this honestly, rather than claiming hybrids always win.
- User uploads can create new source-supported questions but automatic questions are intentionally simple; subjective/coding grading is not automated.
- A fresh student can follow a simple workflow even without OULAD on the computer; offline research has a separate reproducible runner when CSVs are present.

## Technical interview talking points

1. **Data integrity:** Owner-scoped queries, persisted quiz attempts, idempotent exposure logging, versioned documents.
2. **Leakage control:** Cut OULAD early-term events and assessments at the same window; no final outcome as feature; group-disjoint student holdout for repeated enrollments.
3. **Cold start:** TF-IDF + cosine until enough same-catalog interactions exist for SVD. No cross-dataset user joins.
4. **Explanations:** Show selected topic mistakes and rank components, not a mysterious risk probability.
5. **Evaluation:** Held-out Precision@5, Recall@5 and NDCG@5; clustering Silhouette and Davies-Bouldin; RF precision/recall/F1/ROC-AUC; association support/confidence/lift.
6. **Adaptation:** Store explicit feedback and outcomes, recompute the next recommendation; full online retraining is beyond the prototype.
