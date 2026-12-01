# StudyFlow AI v1.4 - Integrated Academic Intelligence Architecture

## Main objective

One narrative: register -> add subjects/materials -> attempt quiz -> StudyFlow observes activity -> identifies topic weaknesses and attention flags -> recommends relevant public resources -> schedules a feasible study session -> records feedback/new quiz results -> updates the learner profile and future recommendations.

```mermaid
flowchart TD
    U[Student registers] --> S[Subject, syllabus, topic and document management]
    S --> Q[Source-supported quiz attempts]
    S --> T[Planner tasks, weekly availability and time logs]
    Q --> DB[(Owner-scoped StudyFlow SQLite)]
    T --> DB
    DB --> P[Shared Student Learning Profile]
    P --> W[Graded weak-topic signals and rule-based academic attention]
    P --> G[Observed study consistency and quiz trends]
    W --> R[TF-IDF and cosine resource ranking]
    G --> N[Explainable Next Best Action ranking]
    R --> N
    N --> D[Dashboard and capacity-constrained Study Planner]
    R --> J[Learning Journey resources and explanations]
    D --> F[Saved study work, quiz outcomes and feedback]
    J --> F
    F --> DB
    X[Offline OULAD / synthetic research] --> M[K-Means, DBSCAN, PCA, Random Forest, Apriori]
    M -. Experimental insights / methodology only .-> P
    C[Coursera metadata] --> CB[Separate cold-start content demonstration]
    I[Eligible public catalog interactions] --> CF[Conditional SVD collaborative signal]
    CF --> R
```

## Operational algorithms - actually integrated in live FastAPI

| Module | Input | Implementation | Output | Scientific limitation |
|---|---|---|---|---|
| Learning Profile | Authenticated quiz answers, topics, tasks, study time | SQL aggregates and explicit proficiency thresholds | Graded topic accuracy, weak topics, trend, evidence flags | Missing grading is not a low score |
| Risk/attention | Wrong-answer proportion, overdue task counts | Explicit deterministic rules | `insufficient_data`, `attention`, `elevated_attention` etc. | **NOT** an OULAD-trained probability |
| Resource ranking | Shared public resource text, learning goals, graded weakness, user feedback | TF-IDF + cosine + bounded bonus; optional TruncatedSVD | Resources, scores, reason and strategy | Rank score is **NOT** likelihood of grade improvement |
| Cold start | Subject and resource text only | TF-IDF/cosine content ranking | Initial recommendations with method `content_cold_start` | No fabricated collaborative data |
| Collaborative SVD | Same-catalog public resource interactions from >=4 accounts and >=16 positive pairs | TruncatedSVD on sparse user-resource matrix | `hybrid_content_svd` when eligible | No private documents or OULAD user join |
| Next Best Action | Deadline urgency, weak quiz topic evidence, planner estimate and priority | Explainable weighted ranking | Ranked activities + reasons | Weights are heuristic, not trained probabilities |
| Study plan | Daily availability minus logged minutes, ranked actions | Greedy capacity-constrained allocation | Full/partial blocks respecting available time | Does not automatically complete tasks |
| Feedback | Exposures, view, bookmark, helpful, not_helpful | Owner-scoped event storage and next-request recalculation | Changed ranking signals and study profile | No causal conclusions |
| Progress | Last 4 scored quizzes and 14-day time history | Latest 2 vs earlier 2, recent week vs prior week | Descriptive observed changes | Not a controlled educational experiment |

## Academic research evaluation - separate from the live application

- CMPE 255: bounded early-term student activity, K-Means, DBSCAN, PCA, Random Forest (with Logistic Regression baseline), Isolation Forest and Apriori.
- CMPE 256: content TF-IDF, collaborative SVD, hybrid, popularity baseline, and ablation with a common leave-one-out holdout.
- OULAD features do not automatically match live StudyFlow features; do not deploy its risk classifier on incompatible user data.
- Synthetic research results are explicitly labeled and are NOT claims about real students.
- Coursera has metadata, no joined student-resource interactions. Use its text for cold-start content examples only.

## New API contracts

`GET /api/intelligence/summary?subject_id=all|{owned subject id}`

- Authentication: `Authorization: Bearer <token>`.
- Returns: `learning_profile`, `academic_risk`, `weak_topics`, `study_pattern`, `performance_change`, `recommended_resources`, `next_best_actions`, `capacity`, `model_context`, `limitations`.
- Each piece uses saved owner-scoped data except catalog-level conditional collaborative scoring; user identities are never exposed.

`GET /api/recommendations?subject_id=all|{owned subject id}&goal=...&limit=6`

- Returns resource objects with `reason`, `strategy` (`content_cold_start` or `hybrid_content_svd`), `score` (ranking score, **not probability**), and `signals` (content similarity, collaborative score, weak-topic bonus, feedback bonus).
- If there is not enough legitimate same-catalog history, SVD does not run.

`POST /api/recommendations/exposures`

- Body: `{"surface":"dashboard","request_id":"unique-view-id","resource_ids":["resource-id"]}`.
- Owner authorization; public subject ownership check; deduplicated by owner + request ID + resource ID.
- Returns `{ "saved": 1, "total": 1 }` (example).

`POST /api/recommendations/{resource_id}/feedback`

- Same existing endpoint. Actions `view`, `bookmark`, `helpful`, `not_helpful`. Latest explicit preference wins; a passive view cannot cancel a prior dislike.

## Privacy, persistence and historical references

- Private uploaded documents and quiz records remain owner-scoped. They are **never** inserted into cross-user collaborative training.
- Added `recommendation_exposures` table through an additive SQLite migration. Existing `data/` must be kept when upgrading.
- Document version and deletion policies from approved My Subjects v1.3 remain unchanged.
- Historical quiz attempts remain when an active topic is removed.
- Resource interactions may reflect fictional demo records and must be treated as such in presentations.

## Technical scope and limitations

- React/Vite frontend and FastAPI backend remain Windows-local and require no paid APIs.
- SVD is refitted on eligible catalog interactions at request time for this small local prototype; cached offline models are recommended for larger multi-user deployments.
- The optional OULAD model is a research experiment, not a source of live per-student probabilistic risk predictions.
- A learner's progress trend does not prove that the recommendations caused any change.
