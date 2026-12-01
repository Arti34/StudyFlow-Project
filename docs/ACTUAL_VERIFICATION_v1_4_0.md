# StudyFlow AI v1.4.0 - Actual verification and model evaluation

## Automated tests performed

- `PYTHONPATH=legacy_research:. python -m pytest -q tests legacy_research/tests`: **41 passed**, 0 failed.
- Python byte-compilation: all modified Python modules compiled successfully.
- TypeScript JSX parsing and transpilation of `frontend/src/StudyFlow.jsx`: 0 syntax diagnostics.
- React-compatible render harness of Learning Journey with an active intelligence summary and an empty/no-intelligence state: passed. This harness is not a full browser/Vite build.
- Both notebooks are valid nbformat 4 files (18 and 16 cells).
- The synthetic research runner executed successfully with 240 generated fictional student records, saving metrics, Apriori rules, PCA/cluster features and recommender method comparisons.
- Cumulative ZIP integrity and safety exclusions verified at packaging time.

## Actual generated synthetic evaluation metrics (seed=42)

| CMPE 255 measurement | Result | Meaning |
|---|---:|---|
| Fictional student enrolments | 240 | Not real OULAD |
| K-Means Silhouette | 0.1667 | Weak/modest separation; no exaggerated cluster-quality claim |
| K-Means Davies-Bouldin | 1.7368 | Descriptive clustering separation |
| PCA variance explained (1st + 2nd) | 0.3517 + 0.1951 | 54.68% combined variance |
| DBSCAN noise points | 51 | Based on selected density parameters |
| Isolation Forest anomalies | 12 | Descriptive outlier flag, not proof of cheating |
| Apriori rules | 264 | Weekly activity association rules, not causation |
| Random Forest class-1 precision | 0.300 | Holdout on fictional outcomes |
| Random Forest class-1 recall | 0.150 | Holdout on fictional outcomes |
| Random Forest class-1 F1 | 0.200 | Holdout on fictional outcomes |
| Random Forest ROC-AUC | 0.607 | Holdout on fictional outcomes |
| Validation-selected model | Logistic Regression | Synthetic test F1 = 0.258, higher than RF class-1 test F1 |

| CMPE 256 method | Precision@5 | Recall@5 | NDCG@5 |
|---|---:|---:|---:|
| Popularity baseline | 0.088 | 0.440 | 0.269 |
| TF-IDF content | 0.056 | 0.280 | 0.177 |
| SVD collaborative | 0.064 | 0.320 | 0.216 |
| Hybrid | 0.080 | 0.400 | 0.229 |
| Hybrid without content | 0.080 | 0.400 | 0.251 |
| Hybrid without collaborative | 0.072 | 0.360 | 0.216 |

25 fictional users evaluated; one held-out positive interaction per user. Recall@5 = HitRate@5 under this one-positive-per-user evaluation. Precision@5 = HitRate@5/5. **Popularity outperformed hybrid in this experiment.** Do not disguise this result. Content-only and hybrid remain important for live personalized cold start and adaptive ranking despite these synthetic held-out numbers.

Coursera metadata: 3,416 deduplicated course titles included for content-only matching. There are no Coursera student-course collaborative labels in the uploaded file.

## Explicit non-verified items

- **Authentic OULAD CSVs were not mounted or discoverable during this build.** No true OULAD model metrics are reported. The bounded loader, date-cutoff protection and execution command are included. `academic/data/OULAD/` may be populated locally.
- A full npm-install / production Vite build against React and a real Windows/Chrome browser was **not executed in this environment**. Frontend parsing/render harness is a weaker check.
- We did not measure causal student outcome improvement, production recommendation latency under load, or real-world generalization of the risk classifier.
- Conditional SVD within the operational app was verified in API tests with four test accounts and eligible interactions; it cannot be assumed active in an otherwise cold-start single-user account.

## Safety and persistence

- The ZIP excludes the private runtime `data/` directory, installed `.venv/`, `frontend/node_modules/`, `.env` secrets and generated `__pycache__` / `.pytest_cache` files.
- Static fictional seed data under `synthetic/data/`, course research metadata under `academic/data/` and synthetic academic experiment outputs are intentionally included. They are not a replacement for the student's saved private SQLite database.
- Database migration adds `recommendation_exposures` idempotently, with owner scope and uniqueness on `(owner_id, request_id, resource_id)`.
