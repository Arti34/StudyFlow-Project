# Course concept mapping and presentation deliverables

These are technically linked but subject-specific research experiments. If instructors require distinct projects and prohibit reuse, obtain prior permission before submitting either shared implementation or recycled material. Do not misrepresent shared code as independently developed work.

## CMPE 255: Student Engagement Pattern Discovery and Early-Risk Analysis

| Course concept | Implementation | Demonstration | Metric / evidence |
| --- | --- | --- | --- |
| KDD / CRISP-DM | Data selection, cleaning, transformation, modeling, interpretation | Explain the pipeline in `notebooks/CMPE255_Data_Mining.ipynb` | README / diagrams |
| EDA and data preprocessing | Early-window OULAD student activity, missingness, imputation | Display missing counts, distributions and cleaned table | Before/after data |
| Feature extraction | Weekly engagement, diversity, score, activity trend | Feature table | Data dictionary |
| K-Means | Standardized student activity features | Cluster scatter plot | Silhouette score |
| PCA | 2-component projection | PCA scatter plot | Explained variance |
| DBSCAN / anomaly detection | DBSCAN, IsolationForest | Noise / anomaly counts | Counts and plots |
| Apriori | Weekly activity baskets | Show top rules | Support, confidence, lift |
| Supervised classification | Random Forest | Confusion matrix and feature importance | F1, accuracy, held-out split |
| AutoML / model comparison | Three scikit-learn baselines | Automated model leaderboard | Test-set F1 |
| Optional PyCaret | `studyflow/automl_optional.py` | Separate environment, optional | PyCaret leaderboard |
| Time series | Weekly activity trend as a feature | Graph by week if added | Time ordering |

## CMPE 256: Explainable Learning-Resource Ranking

| Course concept | Implementation | Demonstration | Evidence |
| --- | --- | --- | --- |
| TF-IDF / vector space model | `TfidfVectorizer` of resource text | Show text match scores | Course lecture slides 99-102 |
| Cosine similarity | Query vs resource vectors | Relevance scores | Course lecture slides 115-116 |
| Content-based filtering | Candidate ranking | Change learning goal | Top-N results |
| Collaborative filtering / SVD | User-item sparse matrix and `TruncatedSVD` | Compare collaborative results | Resource interactions only |
| Association rules | Apriori candidate generation from co-occurrences | Association method and rules | No cross-dataset identity joins |
| Hybrid ranking | Content + CF + association + popularity | Compare methods | Score breakdown |
| Cold start | Content/popularity fallback | Choose New student | Results without interactions |
| Precision / Recall / NDCG | Leave-one-out historical holdout | Run evaluation button | HitRate@5/Recall@5/NDCG@5 |
| Feedback | SQLite likes/dislikes | Dislike a recommendation | Immediate re-ranking; NOT continuous model retraining |
| RAG | TF-IDF evidence retrieval + optional Ollama | Ask a study question | Chunk citations |
| Agents | Transparent deterministic tool router | Ask different types of questions | NOT autonomous multi-agent system |
| AWS/R | Optional R reference ranker + deployment plan | See AWS and R doc | Not AWS-deployed by default |

## Integrity and research limitations

- Default data is **SIMULATED**, not a validated academic population.
- OULAD is historical and the chosen training population is a bounded sample.
- Course descriptions do not provide real student-course preference labels.
- Offline evaluation measures historical held-out activity interactions, not student satisfaction or grade improvement.
- PyCaret, Ollama, AWS, and R execution require separately installed programs and are not asserted as tested by our default smoke test.
