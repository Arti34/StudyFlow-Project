"""Reproducible CMPE 255 + CMPE 256 evaluation runner.

python academic/run_experiments.py --dataset synthetic
python academic/run_experiments.py --dataset oulad --oulad-dir C:/path/to/oulad

Real OULAD metrics are computed only when authentic CSVs are available. Synthetic
metrics are NOT evidence that a recommendation improves real student outcomes.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'legacy_research'))
from studyflow.data import load_demo,load_oulad,load_course_catalog
from studyflow.mining import run_mining
from studyflow.recommend import evaluate_ranking, Recommender


def safe_number(x):
    import math
    try:
        n=float(x)
        return round(n,4) if math.isfinite(n) else None
    except (ValueError, TypeError):return None


def run(dataset='synthetic',oulad_dir=None,output=None,max_students=400,days=56):
    output=Path(output) if output else ROOT/'academic'/'results'/dataset
    output.mkdir(parents=True,exist_ok=True)
    if dataset=='synthetic':
        bundle=load_demo()  # deterministic seed 42 and fictional outcomes
    elif dataset=='oulad':
        if not oulad_dir:raise ValueError('Pass --oulad-dir pointing to the actual OULAD CSV folder.')
        bundle=load_oulad(oulad_dir,max_students=max_students,days=days)
    else:raise ValueError('Unsupported data source')
    mined=run_mining(bundle.students,bundle.events,seed=42)
    evaluation=evaluate_ranking(bundle.resources,bundle.interactions,
        goal_by_student=dict(zip(bundle.students.student_id.astype(str),bundle.students.course_id.astype(str))),
        top_k=5,n_users=25,seed=42)
    if evaluation.empty:raise ValueError('Too few eligible user-item interactions for ranking evaluation.')
    classified=mined['classification']
    rf_report=(classified or {}).get('report',{}).get('1',{})
    metrics={'source':bundle.source,'notes':bundle.notes,
        'data_mining':{'n_student_enrolments':int(mined['n_students']),
            'feature_columns':['total_clicks','active_days','activity_events','early_assessment_score',
              'activity_diversity','weekly_click_std','weekly_click_trend','clicks_per_active_day'],
            'kmeans_silhouette':safe_number(mined['silhouette']),
            'kmeans_davies_bouldin':safe_number(mined['davies_bouldin']),
            'pca_first_two_explained_variance_ratio':[safe_number(x) for x in mined['pca_variance']],
            'dbscan_noise_count':int(mined['dbscan_noise_count']),
            'isolation_forest_anomalies':int(mined['anomaly_count']),
            'apriori_rule_count':len(mined['rules']),
            'risk_random_forest':{'precision':safe_number(rf_report.get('precision')),
                 'recall':safe_number(rf_report.get('recall')),
                 'f1':safe_number(rf_report.get('f1-score')),
                 'support':rf_report.get('support'),
                 'roc_auc':(classified or {}).get('test_roc_auc_random_forest'),
                 'confusion_matrix':(classified or {}).get('confusion'),
                 'test_rows':(classified or {}).get('test_rows'),
                 'split_type':(classified or {}).get('split_type')},
            'chosen_validation_model':(classified or {}).get('best_model'),
            'chosen_model_test_f1':(classified or {}).get('best_model_test_f1')},
        'recommendation':{'evaluation_type':'per-user leave-one-out; latest activity when last_day exists',
            'relevance':'held-out positive student-resource interaction, not learning gain',
            'k':5,'methods':evaluation.to_dict('records')},
        'limitations':['Models trained on this experiment dataset are not used to assign probabilities to live StudyFlow users.',
            'Synthetic outcomes reflect the generator assumptions; all scores are demonstration-only.' if dataset=='synthetic' else
            'OULAD outcomes are observational, not causal; individual application profiles have different inference features.']}
    (output/'metrics.json').write_text(json.dumps(metrics,indent=2,default=str),encoding='utf-8')
    mined['features'].to_csv(output/'student_features_and_clusters.csv',index=False)
    mined['rules'].to_csv(output/'apriori_rules.csv',index=False)
    mined['automl_leaderboard'].to_csv(output/'model_validation.csv',index=False)
    evaluation.to_csv(output/'recommender_comparison_and_ablation.csv',index=False)
    # Coursera metadata is independent of OULAD identities. This is a separate
    # actual content-ranking example and is NOT a collaborative evaluation.
    course_csv=ROOT/'academic'/'data'/'Coursera.csv'
    if course_csv.exists():
        catalog=load_course_catalog(course_csv)
        empty=bundle.interactions.iloc[:0].copy()
        empty=empty[['student_id','resource_id','rating']]
        course_recommender=Recommender(catalog,empty,seed=42)
        top=course_recommender.recommend('data mining clustering apriori recommendations',None,method='content',top_k=8)
        top[['resource_id','title','topics','score','reason','url']].to_csv(output/'coursera_content_only_example.csv',index=False)
        metrics['coursera_content_only']={'courses_after_deduplication':int(len(catalog)),
            'warning':'Coursera metadata is NOT joined with OULAD students and has no collaborative labels.'}
        (output/'metrics.json').write_text(json.dumps(metrics,indent=2,default=str),encoding='utf-8')
    print(json.dumps({'source':bundle.source,'output':str(output),
        'student_enrolments':mined['n_students'],'apriori_rules':len(mined['rules']),
        'evaluation_users':int(evaluation.users_evaluated.iloc[0]),
        'recommendation_methods':evaluation.algorithm.tolist()},indent=2))
    return metrics

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--dataset',choices=['synthetic','oulad'],default='synthetic')
    parser.add_argument('--oulad-dir',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--max-students',type=int,default=400)
    parser.add_argument('--days',type=int,default=56)
    args=parser.parse_args()
    run(**vars(args))
