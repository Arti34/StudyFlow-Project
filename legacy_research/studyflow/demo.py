"""Generate fully synthetic, clearly labeled sample data for a zero-download demo.

All outcomes and feedback here are SIMULATED. Do not present estimates from
this data as results about real students or real-world recommender quality.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CATALOG = [
    ("R01", "Python Basics", "Variables loops functions and hands-on Python practice", "python,programming,foundations", "Beginner", 45, 0.94, "https://docs.python.org/3/tutorial/"),
    ("R02", "Python Data Structures", "Lists dictionaries sets and tuples in Python", "python,programming,foundations", "Beginner", 40, 0.89, "https://docs.python.org/3/tutorial/datastructures.html"),
    ("R03", "Pandas Introduction", "Read CSV datasets and manipulate tables and data frames", "python,pandas,data processing", "Beginner", 55, 0.92, "https://pandas.pydata.org/docs/getting_started/index.html"),
    ("R04", "Pandas Missing Data", "Handle missing values and data cleaning with pandas", "pandas,data cleaning,imputation", "Intermediate", 55, 0.88, "https://pandas.pydata.org/docs/user_guide/missing_data.html"),
    ("R05", "NumPy Fundamentals", "Arrays vectorized operations and numerical Python", "python,numpy,mathematics", "Beginner", 50, 0.90, "https://numpy.org/doc/stable/user/quickstart.html"),
    ("R06", "Data Visualization with Matplotlib", "Histograms plots scatter charts visualization fundamentals", "visualization,eda,python", "Beginner", 45, 0.85, "https://matplotlib.org/stable/tutorials/index.html"),
    ("R07", "Exploratory Data Analysis", "Analyze distributions correlations and missing data", "eda,data analysis,statistics", "Beginner", 60, 0.92, "https://pandas.pydata.org/docs/user_guide/visualization.html"),
    ("R08", "Feature Engineering", "Scale numeric features encode categoricals and create pipelines", "features,preprocessing,sklearn", "Intermediate", 60, 0.89, "https://scikit-learn.org/stable/modules/preprocessing.html"),
    ("R09", "K-Means Clustering", "K means unsupervised grouping and cluster evaluation", "clustering,kmeans,data mining", "Intermediate", 55, 0.91, "https://scikit-learn.org/stable/modules/clustering.html#k-means"),
    ("R10", "DBSCAN Clustering", "Density-based clustering and detecting noise points", "clustering,dbscan,anomaly", "Intermediate", 45, 0.86, "https://scikit-learn.org/stable/modules/clustering.html#dbscan"),
    ("R11", "PCA Dimensionality Reduction", "Principal component analysis variance and projections", "pca,dimensionality reduction,algebra", "Intermediate", 60, 0.87, "https://scikit-learn.org/stable/modules/decomposition.html#pca"),
    ("R12", "Apriori and Association Rules", "Association rule mining support confidence lift and frequent sets", "apriori,association rules,data mining", "Intermediate", 55, 0.93, "https://rasbt.github.io/mlxtend/user_guide/frequent_patterns/apriori/"),
    ("R13", "Introduction to Machine Learning", "Train/test split and basic supervised learning classification", "machine learning,classification,sklearn", "Beginner", 55, 0.94, "https://scikit-learn.org/stable/supervised_learning.html"),
    ("R14", "Random Forest Models", "Random forest training prediction and feature importance", "random forest,classification,machine learning", "Intermediate", 60, 0.87, "https://scikit-learn.org/stable/modules/ensemble.html#forest"),
    ("R15", "Model Evaluation and Validation", "Cross validation confusion matrix precision recall and model quality", "evaluation,metrics,validation", "Intermediate", 45, 0.92, "https://scikit-learn.org/stable/modules/model_evaluation.html"),
    ("R16", "Text Similarity with TF-IDF", "Text vectorization cosine similarity and retrieval", "nlp,tfidf,recommender systems", "Intermediate", 50, 0.90, "https://scikit-learn.org/stable/modules/feature_extraction.html#text-feature-extraction"),
    ("R17", "Nearest Neighbors", "Similarity metrics nearest neighbor search and information retrieval", "similarity,recommender systems,retrieval", "Intermediate", 50, 0.83, "https://scikit-learn.org/stable/modules/neighbors.html"),
    ("R18", "SVD and Matrix Factorization", "Matrix decomposition sparse user item signals and latent factors", "svd,collaborative filtering,recommender systems", "Advanced", 65, 0.87, "https://scikit-learn.org/stable/modules/decomposition.html#truncated-singular-value-decomposition-and-latent-semantic-analysis"),
    ("R19", "Recommendation Evaluation", "Evaluate top k ranking quality using recall and ndcg", "recommender systems,ranking,evaluation", "Advanced", 50, 0.91, "https://scikit-learn.org/stable/modules/model_evaluation.html"),
    ("R20", "RAG Fundamentals", "Retrieval augmented generation grounded text search and citations", "rag,nlp,retrieval", "Intermediate", 55, 0.88, "https://python.langchain.com/docs/tutorials/rag/"),
    ("R21", "FastAPI Tutorial", "Build REST endpoints in Python and validate requests", "python,fastapi,backend", "Intermediate", 55, 0.86, "https://fastapi.tiangolo.com/tutorial/"),
    ("R22", "Streamlit Documentation", "Build interactive data applications with Streamlit", "python,streamlit,frontend", "Beginner", 45, 0.89, "https://docs.streamlit.io/develop/tutorials"),
    ("R23", "SQL for Analytics", "SQL queries relational tables and grouping datasets", "sql,data engineering,analytics", "Beginner", 55, 0.91, "https://www.sqlite.org/lang_select.html"),
    ("R24", "Time Series Features", "Rolling windows aggregations and sequential behavior", "time series,feature engineering,windows", "Intermediate", 50, 0.84, "https://pandas.pydata.org/docs/user_guide/window.html"),
]

ACTIVITY = ["forumng", "quiz", "resource", "oucontent", "url", "homepage", "subpage", "assign", "page", "glossary"]

def generate_demo(output_dir=None, seed=42, n_students=240):
    rng=np.random.default_rng(seed)
    path=Path(output_dir) if output_dir else ROOT / "data" / "demo"
    path.mkdir(parents=True,exist_ok=True)
    resources=pd.DataFrame(CATALOG,columns=["resource_id","title","description","topics","level","duration_minutes","popularity","url"])
    resources.to_csv(path/"resources.csv",index=False)
    students=[]; events=[]; interactions=[]
    for ix in range(n_students):
        sid=f"S{ix+1:04d}"
        group=ix % 4
        base_eng=[0.85,1.45,2.2,3.4][group]
        courses=["Data Mining","Python","Machine Learning","Recommender Systems"]
        course=courses[group]
        week_activity=[]
        for week in range(1,5):
            picks=rng.choice(ACTIVITY,size=int(rng.integers(3,7)),replace=False)
            n_clicks=0
            for activity in picks:
                clicks=int(max(1,rng.poisson(3*base_eng)))
                events.append((sid,course,week,activity,clicks))
                n_clicks+=clicks
            week_activity.append(n_clicks)
        total=int(sum(week_activity))
        active=int(max(1,sum(x>6 for x in week_activity)*int(rng.integers(2,6))))
        score=float(np.clip(38 + 7*base_eng + 0.08*total + rng.normal(0,15),0,100))
        risk_score=0.64-0.0024*total-0.001*score
        result="Fail" if rng.random()<float(np.clip(risk_score,0.04,0.62)) else ("Distinction" if score>83 else "Pass")
        students.append((sid,course,total,active,len(picks)*4,round(score,1),result))
        preferred_topics=["python", "data mining", "recommender systems", "machine learning"][group]
        weights=[]
        for row in resources.itertuples(index=False):
            match=float(preferred_topics in (row.topics+" "+row.description).lower())
            weights.append(0.2+1.7*match+0.7*row.popularity)
        probs=np.array(weights)/sum(weights)
        k=int(rng.integers(7,13))
        selected=rng.choice(resources.resource_id,size=k,replace=False,p=probs)
        for item in selected:
            rating=int(rng.integers(3,6))
            interactions.append((sid,item,rating))
    pd.DataFrame(students,columns=["student_id","course_id","total_clicks","active_days","activity_events","early_assessment_score","final_result"]).to_csv(path/"students.csv",index=False)
    pd.DataFrame(events,columns=["student_id","course_id","week","activity_type","clicks"]).to_csv(path/"events.csv",index=False)
    pd.DataFrame(interactions,columns=["student_id","resource_id","rating"]).to_csv(path/"interactions.csv",index=False)
    return path

if __name__=="__main__":
    print("Generated SIMULATED sample data in",generate_demo())
