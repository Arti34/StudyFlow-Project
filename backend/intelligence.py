"""StudyFlow AI shared, evidence-traceable academic intelligence.

Operational features use StudyFlow's *own* quizzes, task records and public resource
catalog. The OULAD offline models are NOT applied to incompatible app features.
Collaborative SVD uses only interactions on the app's shared public catalog.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
import math
import re

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import TruncatedSVD
from scipy.sparse import csr_matrix

from .db import row, rows
from .dashboard_service import local_dates, plan_for, time_totals
from .learning_profile import profile_for

POSITIVE = {'helpful': 3.0, 'bookmark': 2.5, 'view': 1.0}
NEGATIVE = {'not_helpful'}


def _last_feedback(c, user_id):
    """Last explicit preference wins; a view cannot overwrite a previous opinion."""
    seen={}
    for r in rows(c, '''SELECT resource_id,action,at,id FROM interactions
       WHERE owner_id=? ORDER BY at ASC,id ASC''', (user_id,)):
        rid=r['resource_id']; action=r['action']
        if action != 'view' or rid not in seen:
            seen[rid]=action
    return seen


def _collaborative_scores(c, catalog):
    """Train an implicit SVD on a SINGLE public-resource item universe.

    Never use private documents, synthetic student IDs or OULAD user IDs in the
    live application's matrix. Return unavailable if the population is too small.
    """
    ids=[r['id'] for r in catalog]
    if len(ids)<6:
        return {}, 'insufficient_catalog'
    values=rows(c, '''SELECT i.owner_id,i.resource_id,i.action,i.at FROM interactions i
       JOIN resources r ON r.id=i.resource_id
       WHERE i.action IN ('helpful','bookmark','view','not_helpful')
       ORDER BY i.owner_id,i.resource_id,i.at,i.id LIMIT 50000''')
    index={rid:j for j,rid in enumerate(ids)}
    latest={}
    # Explicit negative feedback invalidates a previous positive; mere view doesn't.
    for x in values:
        key=(x['owner_id'],x['resource_id'])
        if x['resource_id'] not in index:continue
        if x['action']!='view' or key not in latest:
            latest[key]=0.0 if x['action'] in NEGATIVE else POSITIVE[x['action']]
    latest={key:value for key,value in latest.items() if value>0}
    users=sorted({uid for uid,_ in latest})
    if len(users)<4 or len(latest)<16:
        return {},'insufficient_interactions'
    umap={uid:j for j,uid in enumerate(users)}
    matrix=csr_matrix(([val for val in latest.values()],
       ([umap[k[0]] for k in latest], [index[k[1]] for k in latest])),
       shape=(len(users),len(ids)))
    components=min(10, matrix.shape[0]-1, matrix.shape[1]-1)
    if components<2:
        return {},'insufficient_matrix_rank'
    svd=TruncatedSVD(n_components=components,random_state=42)
    try:
        latent=svd.fit_transform(matrix)
        reconstructed=latent @ svd.components_
    except (ValueError,RuntimeError,FloatingPointError):
        return {},'svd_unavailable'
    return {uid:{rid:float(reconstructed[umap[uid],j]) for j,rid in enumerate(ids)}
            for uid in users},'ready'


def _topic_alias_match(learner_topic, catalog_topic):
    # Match a concise user heading such as 'Apriori' to catalog topic
    # 'Apriori Association Rules', or 'PCA' to 'Principal Component Analysis'.
    words=lambda text:re.findall(r'[a-z0-9]+',str(text).lower())
    a,b=words(learner_topic),words(catalog_topic)
    if not a or not b:return False
    x,y=set(a),set(b)
    return bool((x & y) and (len(x & y)/len(x)>=.5) and max(len(w) for w in x & y)>=3) or (
        len(a)==1 and len(a[0])>=2 and a[0]==''.join(w[0] for w in b))


def recommend_for(c, user, subject_id=None, goal='', limit=6):
    """Rank owned-subject PUBLIC resources; individualized content + feedback + SVD.

    Returns prior UI-compatible fields plus honest algorithm metadata. The
    offline academic evaluation must validate models, not this heuristic score.
    """
    subjects=rows(c,'SELECT code,name FROM subjects WHERE owner_id=?'+
       (' AND id=?' if subject_id else ''),
       (user['id'],subject_id) if subject_id else (user['id'],))
    if not subjects:return []
    codes=sorted({s['code'] for s in subjects})
    catalog=rows(c,'SELECT * FROM resources WHERE code IN ('+','.join('?' for _ in codes)+') ORDER BY id',codes)
    if not catalog:return []
    profile=profile_for(c,user,subject_id)
    weak=[x for x in profile['topics'] if x['proficiency']=='needs_practice']
    weak.sort(key=lambda x:(-(x['incorrect_answers']), x['name']))
    subject_names=' '.join(s['name'] for s in subjects)
    query=(' '.join([goal,subject_names]+[t['name'] for t in weak[:3]])).strip()
    texts=[(r['title']+' '+r['topic_name']+' '+r['description']) for r in catalog]
    try:
        tfidf=TfidfVectorizer(stop_words='english',ngram_range=(1,2),max_features=8000)
        matrix=tfidf.fit_transform(texts+[query])
        cosine=cosine_similarity(matrix[:-1],matrix[-1]).ravel()
    except ValueError:
        cosine=np.zeros(len(catalog))
    history=_last_feedback(c,user['id'])
    reconstructed,state=_collaborative_scores(c,catalog)
    collab=reconstructed.get(user['id']) if state=='ready' else None
    hybrid=collab is not None
    collaborative_raw=np.array([collab.get(r['id'],0) if collab else 0 for r in catalog],dtype=float)
    if hybrid:
        lo,hi=float(np.min(collaborative_raw)),float(np.max(collaborative_raw))
        collaborative=(collaborative_raw-lo)/(hi-lo) if hi>lo else np.zeros(len(catalog))
    else:collaborative=np.zeros(len(catalog))
    # Only validated grading evidence earns a weak-topic bonus. Do not infer
    # weakness from missing quiz answers or from topic names alone.
    results=[]
    for idx,r in enumerate(catalog):
        if history.get(r['id'])=='not_helpful':continue
        weak_topic=next((t for t in weak if _topic_alias_match(t['name'],r['topic_name'])),None)
        weakness_bonus=min(.18,weak_topic['incorrect_answers']*.045) if weak_topic else 0
        feedback_bonus=.12 if history.get(r['id'])=='helpful' else .06 if history.get(r['id'])=='bookmark' else 0
        # Content scores are on [0,1]. We avoid claiming these are
        # probabilities, or that a held-out metric was measured live.
        content=float(cosine[idx]);cf=float(collaborative[idx])
        score=((.67*content+.23*cf) if hybrid else .90*content)+weakness_bonus+feedback_bonus
        reasons=[]
        if weak_topic:reasons.append(f'{weak_topic["incorrect_answers"]} incorrect graded answers on {weak_topic["name"]}')
        elif content>0:reasons.append('Matches your subject and current learning goal')
        else:reasons.append('Available in your subject resource catalog')
        if hybrid and cf>.4:reasons.append('Similar public-resource interaction patterns (SVD)')
        if feedback_bonus:reasons.append('You previously saved or marked this resource helpful')
        results.append({**r,'score':round(score,4),'reason':'; '.join(reasons),
            'estimated_minutes':20 if r['kind']=='explainer' else 30,
            'strategy':'hybrid_content_svd' if hybrid else 'content_cold_start',
            'signals':{'content_similarity':round(content,4),'collaborative_score':round(cf,4),
                       'weak_topic_bonus':round(weakness_bonus,4),'feedback_bonus':round(feedback_bonus,4)},
            'provenance_label':'FICTIONAL demo resource' if r['provenance']=='synthetic' else r['provenance']})
    return sorted(results,key=lambda r:(-r['score'],r['title']))[:max(1,min(20,limit))]


def intelligence_summary(c,user,subject_id=None, limit=3):
    """One continuous story, without causal / model-probability exaggeration."""
    profile=profile_for(c,user,subject_id)
    weak=sorted([x for x in profile['topics'] if x['proficiency']=='needs_practice'],
                key=lambda x:(-x['incorrect_answers'],x['name']))
    grade_query='''SELECT score,submitted_at,id FROM quiz_attempts WHERE owner_id=?
      AND status='submitted' AND score IS NOT NULL'''
    params=[user['id']]
    if subject_id:
        grade_query+=' AND subject_id=?';params.append(subject_id)
    grades=rows(c,grade_query+' ORDER BY submitted_at,id',params)
    if len(grades)>=4:
        baseline=round(sum(g['score'] for g in grades[-4:-2])/2,1)
        recent=round(sum(g['score'] for g in grades[-2:])/2,1)
        delta=round(recent-baseline,1)
        trend='improving' if delta>=5 else 'declining' if delta<=-5 else 'roughly_stable'
        performance={'status':trend,'earlier_two_quiz_average_pct':baseline,
                     'latest_two_quiz_average_pct':recent,'difference_percentage_points':delta,
                     'interpretation':'Descriptive comparison only; not proof of recommendation impact.'}
    else:
        performance={'status':'insufficient_quiz_history','graded_quizzes':len(grades),
                     'interpretation':'Four submitted scored quizzes are needed for a simple two-vs-two comparison.'}
    today=local_dates(user)[0]
    _,byday=time_totals(c,user,subject_id)
    this_week=sum(byday.get((today-timedelta(days=i)).isoformat(),0) for i in range(7))
    earlier=sum(byday.get((today-timedelta(days=i)).isoformat(),0) for i in range(7,14))
    plan=plan_for(c,user,subject_id,limit=3)
    resources=recommend_for(c,user,subject_id,limit=limit)
    return {'method':'learning_profile_plus_explainable_recommendations_v1',
        'student_data_source':'student_owned_saved_application_records',
        'learning_profile':profile,
        'weak_topics':weak[:5],
        'academic_risk':profile['academic_risk'],
        'study_pattern':{'recent_7_days_minutes':round(this_week),
                         'previous_7_days_minutes':round(earlier),
                         'active_days_in_last_28':profile['study']['days_with_study_in_last_28']},
        'performance_change':performance,
        'recommended_resources':[{k:r[k] for k in ('id','title','topic_name','reason','strategy','score','estimated_minutes')} for r in resources],
        'next_best_actions':plan['suggestions'],
        'capacity':{k:plan[k] for k in ('daily_available_minutes','spent_today_minutes','remaining_capacity_minutes','suggested_minutes')},
        'model_context':{'live_risk':'deterministic rules, not trained OULAD probability',
            'live_recommendations':resources[0]['strategy'] if resources else 'no_available_resources',
            'offline_data_mining':'OULAD offline experiments are separate until inference features match; synthetic experiment results are labeled'},
        'limitations':['Study behavior is observed, not a causal effect of recommendations.',
                       'Collaborative scoring is used only when enough same-catalog public resource interactions exist.',
                       'No private documents from other students are used.']}
