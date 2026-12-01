"""KDD, feature engineering, clustering, anomalies, association rules, AutoML-lite.
We deliberately exclude final_result from model input to prevent target leakage.
"""
from itertools import combinations
from collections import Counter
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, DBSCAN
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier, IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import silhouette_score, davies_bouldin_score, classification_report, confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split, GroupShuffleSplit
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer

FEATURES=['total_clicks','active_days','activity_events','early_assessment_score',
          'activity_diversity','weekly_click_std','weekly_click_trend','clicks_per_active_day']


def build_features(students: pd.DataFrame,events:pd.DataFrame) -> pd.DataFrame:
    df=students.copy()
    df=df.drop_duplicates('student_id')
    evt=events.copy()
    if not evt.empty:
        div=evt.groupby('student_id')['activity_type'].nunique().rename('activity_diversity')
        weekly=evt.groupby(['student_id','week'])['clicks'].sum().reset_index()
        stats=weekly.groupby('student_id')['clicks'].agg(weekly_click_std='std').reset_index()
        trends=weekly.sort_values('week').groupby('student_id')['clicks'].agg(
            lambda v: float(v.iloc[-1]-v.iloc[0]) if len(v)>1 else 0).rename('weekly_click_trend')
        df=df.merge(div,on='student_id',how='left').merge(stats,on='student_id',how='left').merge(trends,on='student_id',how='left')
    else:
        for name in ['activity_diversity','weekly_click_std','weekly_click_trend']:df[name]=0
    for col in ['total_clicks','active_days','activity_events','early_assessment_score']:
        if col not in df: df[col]=np.nan
    df['clicks_per_active_day']=df['total_clicks']/df['active_days'].replace(0,np.nan)
    df['at_risk']=df['final_result'].astype(str).str.lower().isin(['fail','withdrawn']).astype(int)
    return df


def association_rules(baskets: list[set],min_support:float=.06,min_confidence:float=.25,max_size:int=3,limit_items:int=80) -> pd.DataFrame:
    """Apriori frequent-itemset join/prune, bounded for reproducible CPU performance."""
    baskets=[set(str(v) for v in basket) for basket in baskets if basket]
    columns=['antecedent','consequent','support','confidence','lift','antecedent_support','consequent_support']
    if not baskets:return pd.DataFrame(columns=columns)
    counts=Counter(x for basket in baskets for x in basket)
    top={x for x,_ in counts.most_common(limit_items)}
    baskets=[b & top for b in baskets]
    n=len(baskets)
    support={frozenset([v]):c/n for v,c in counts.items() if v in top and c/n>=min_support}
    level=set(support)
    all_freq=dict(support)
    for size in range(2,max_size+1):
        candidates={frozenset(a|b) for a in level for b in level if len(a|b)==size}
        candidates={c for c in candidates if all(frozenset(part) in level for part in combinations(c,size-1))}
        if not candidates:break
        curr={cand:sum(cand.issubset(b) for b in baskets)/n for cand in candidates}
        level={cand for cand,sup in curr.items() if sup>=min_support}
        all_freq.update({cand:curr[cand] for cand in level})
    rows=[]
    for itemset,sup in all_freq.items():
        if len(itemset)<2:continue
        for n_ant in range(1,len(itemset)):
            for subset in combinations(sorted(itemset),n_ant):
                ant=frozenset(subset); cons=itemset-ant
                asup=all_freq.get(ant); csup=all_freq.get(cons)
                if not asup or not csup:continue
                confidence=sup/asup
                lift=confidence/csup
                if confidence>=min_confidence:
                    rows.append({'antecedent':', '.join(sorted(ant)),'consequent':', '.join(sorted(cons)),
                                 'support':round(sup,4),'confidence':round(confidence,4),
                                 'lift':round(lift,4),'antecedent_support':round(asup,4),
                                 'consequent_support':round(csup,4)})
    return pd.DataFrame(rows,columns=columns).sort_values(['lift','confidence','support'],ascending=False).reset_index(drop=True)


def activity_rules(events: pd.DataFrame, min_support: float=.075) -> pd.DataFrame:
    """Transaction = (student, week), NOT total student course history."""
    grouped=events.groupby(['student_id','week'])['activity_type'].agg(lambda s:set(s.astype(str)))
    return association_rules(list(grouped),min_support,min_confidence=.3,max_size=3,limit_items=30)


def run_mining(students:pd.DataFrame,events:pd.DataFrame,seed:int=42)->dict:
    df=build_features(students,events)
    imputer=SimpleImputer(strategy='median',keep_empty_features=True)
    scaled=StandardScaler().fit_transform(imputer.fit_transform(df[FEATURES]))
    n=len(df)
    if n<10:raise ValueError('At least 10 students are needed for mining experiments.')
    k=min(4,max(2,n//25))
    km=KMeans(n_clusters=k,random_state=seed,n_init=10).fit(scaled)
    df['cluster']=km.labels_
    silhouette=float(silhouette_score(scaled,km.labels_)) if len(set(km.labels_))>1 else float('nan')
    davies=float(davies_bouldin_score(scaled,km.labels_)) if len(set(km.labels_))>1 else float('nan')
    pca=PCA(n_components=2,random_state=seed).fit(scaled)
    coords=pca.transform(scaled)
    df['pca_x']=coords[:,0];df['pca_y']=coords[:,1]
    density=DBSCAN(eps=1.7,min_samples=5).fit_predict(scaled)
    df['dbscan_cluster']=density
    df['anomaly']=IsolationForest(n_estimators=100,contamination=.05,random_state=seed).fit_predict(scaled)==-1
    classification=None
    leaderboard=[]
    if df.at_risk.nunique()==2 and df.at_risk.value_counts().min()>=4:
        # OULAD enrolment keys are module|presentation|student. Multiple
        # enrolments by the SAME real student cannot cross the holdout boundary.
        groups=df.student_id.astype(str).str.rsplit('|',n=1).str[-1]
        group_aware=bool(groups.duplicated().any())
        if group_aware:
            tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=seed).split(df,df.at_risk,groups))
            idx_train,idx_test=np.asarray(tr),np.asarray(te)
            local_fit,local_val=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=seed+1).split(df.iloc[idx_train],df.at_risk.iloc[idx_train],groups.iloc[idx_train]))
            idx_fit,idx_val=idx_train[local_fit],idx_train[local_val]
        else:
            idx_train,idx_test=train_test_split(np.arange(n),test_size=.25,random_state=seed,stratify=df.at_risk)
            idx_fit,idx_val=train_test_split(idx_train,test_size=.25,random_state=seed,stratify=df.at_risk.iloc[idx_train])
        # IMPORTANT: fit imputation/scaling on TRAIN ONLY, and select on validation.
        x_train,x_test=df.iloc[idx_train][FEATURES],df.iloc[idx_test][FEATURES]
        y_train,y_test=df.at_risk.iloc[idx_train],df.at_risk.iloc[idx_test]
        x_fit,x_val=df.iloc[idx_fit][FEATURES],df.iloc[idx_val][FEATURES]
        y_fit,y_val=df.at_risk.iloc[idx_fit],df.at_risk.iloc[idx_val]
        models={
            'Logistic Regression':make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),LogisticRegression(max_iter=500,random_state=seed)),
            'Random Forest':make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),RandomForestClassifier(n_estimators=120,min_samples_leaf=2,random_state=seed)),
            'Hist Gradient Boosting':make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),HistGradientBoostingClassifier(max_iter=80,random_state=seed))
        }
        for name,model in models.items():
            model.fit(x_fit,y_fit)
            pred=model.predict(x_val)
            leaderboard.append({'model':name,'validation_f1':round(float(f1_score(y_val,pred,zero_division=0)),3),
                                'validation_accuracy':round(float((pred==y_val).mean()),3)})
        # Select on validation only; final test has NOT been touched by selection.
        best=max(leaderboard,key=lambda x:(x['validation_f1'],x['validation_accuracy']))['model']
        for model in models.values(): model.fit(x_train,y_train)
        best_pred=models[best].predict(x_test)
        rf=models['Random Forest']
        preds=rf.predict(x_test)
        df['estimated_risk']=np.nan
        df.loc[df.index[idx_test],'estimated_risk']=rf.predict_proba(x_test)[:,1]
        classification={'report':classification_report(y_test,preds,zero_division=0,output_dict=True),
                        'confusion':confusion_matrix(y_test,preds,labels=[0,1]).tolist(),
                        'test_roc_auc_random_forest':round(float(roc_auc_score(y_test,rf.predict_proba(x_test)[:,1])),3) if y_test.nunique()==2 else None,
                        'test_rows':len(y_test),
                        'split_type':'student-group-disjoint' if group_aware else 'stratified-enrolment',
                        'importance':pd.DataFrame({'feature':FEATURES,'importance':rf.named_steps['randomforestclassifier'].feature_importances_}).sort_values('importance',ascending=False),
                        'best_model':best,'best_model_test_f1':round(float(f1_score(y_test,best_pred,zero_division=0)),3),
                        'note':'Model selected on validation; evaluated on untouched test. Association, not causal proof. Synthetic data when using demo.'}
    return {'features':df,'silhouette':silhouette,'davies_bouldin':davies,'pca_variance':pca.explained_variance_ratio_.tolist(),
            'dbscan_noise_count':int((density==-1).sum()),'anomaly_count':int(df['anomaly'].sum()),
            'rules':activity_rules(events),'classification':classification,
            'automl_leaderboard':pd.DataFrame(leaderboard).sort_values('validation_f1',ascending=False) if leaderboard else pd.DataFrame(),
            'n_students':n}
