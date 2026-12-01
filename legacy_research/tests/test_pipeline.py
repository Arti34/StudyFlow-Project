import numpy as np
import pandas as pd
import pytest
from studyflow.demo import generate_demo
from studyflow.data import load_demo,load_course_catalog,load_oulad
from studyflow.mining import build_features,run_mining,association_rules,FEATURES
from studyflow.recommend import Recommender,evaluate_ranking
from studyflow.planner import prioritize
from studyflow.feedback import get,save,summary
from studyflow.knowledge import LocalKnowledge,route_question
from studyflow.operations import psi,compare_early_late,benchmark

@pytest.fixture(scope='module')
def demo():
    return load_demo()

def test_synthetic_generator_and_schema(tmp_path):
    generate_demo(tmp_path,n_students=30,seed=11)
    profiles=pd.read_csv(tmp_path/'students.csv')
    interaction=pd.read_csv(tmp_path/'interactions.csv')
    assert len(profiles)==30 and profiles.student_id.is_unique
    assert set(interaction.student_id)<=set(profiles.student_id)

def test_mining_honest_features_and_models(demo):
    assert 'final_result' not in FEATURES and 'at_risk' not in FEATURES
    feature=build_features(demo.students,demo.events)
    assert len(feature)==len(demo.students)
    mined=run_mining(demo.students,demo.events)
    assert len(mined['features'])==len(demo.students)
    assert 0<=mined['anomaly_count']<=len(demo.students)
    assert 0<=len(mined['rules'])
    assert np.isfinite(mined['silhouette'])
    assert len(mined['automl_leaderboard'])==3

def test_apriori_support_confidence_lift():
    rules=association_rules([{'quiz','forum'},{'quiz','forum'},{'quiz'},{'resource'}],.3,.4,max_size=2)
    match=rules[(rules.antecedent=='forum')&(rules.consequent=='quiz')].iloc[0]
    assert match.support==.5 and match.confidence==1.0
    assert match.lift==pytest.approx(4/3,abs=.001)

def test_recommender_methods_and_holdout(demo):
    model=Recommender(demo.resources,demo.interactions)
    sid=demo.students.student_id.iloc[0]
    for method in ['content','collaborative','association','hybrid','popularity']:
        recommended=model.recommend('data mining python',sid,method,top_k=6)
        assert len(recommended)>0 and len(recommended)<=6
        assert not (set(recommended.resource_id)&model.user_resources[sid])
        assert recommended.score.notna().all()
    ev=evaluate_ranking(demo.resources,demo.interactions,dict(zip(demo.students.student_id,demo.students.course_id)),top_k=5,n_users=8)
    assert set(ev.algorithm)=={'content','collaborative','popularity','hybrid','hybrid_no_content','hybrid_no_collaborative'}
    assert ev['Precision@5'].between(0,1).all() and ev['NDCG@5'].between(0,1).all()
    assert ev['HitRate@5'].between(0,1).all()

def test_new_user_and_feedback(tmp_path,demo):
    model=Recommender(demo.resources,demo.interactions)
    res=model.recommend('learn python','brand-new-user')
    assert not res.empty
    path=tmp_path/'feedback.sqlite3'
    item=res.resource_id.iloc[0]
    save('new',item,-1,path)
    assert get('new',path)[item]==-1
    reranked=model.recommend('learn python','new',feedback=get('new',path))
    assert item not in set(reranked.resource_id)
    assert summary(path)[-1]==1
    with pytest.raises(ValueError):save('new',item,0,path)

def test_planner():
    tasks=pd.DataFrame({'task':['soon','later'],'due_date':['2026-12-01','2026-12-15'],'hours':[2,5],'importance':[5,2]})
    result=prioritize(tasks,2,today=pd.Timestamp('2026-11-30').date())
    assert result.task.iloc[0]=='soon'
    assert result.hours_suggested_today.sum()<=2

def test_rag_and_monitoring(demo):
    kb=LocalKnowledge()
    passages=kb.search('Apriori support confidence lift')
    assert passages and passages[0].source=='data_mining.md'
    assert kb.answer('Apriori')['mode']=='retrieval'
    assert route_question('Recommend a course')=='recommendation'
    assert route_question('I have a deadline')=='study_planner'
    assert np.isfinite(compare_early_late(demo.events))
    assert psi([1,2,3,4,5,6,7],[2,2,3,3,4,5,6])>=0
    assert len(benchmark(Recommender(demo.resources,demo.interactions),'S0001',repeats=2))==3

def test_course_catalog_column_variants(tmp_path):
    p=tmp_path/'coursera.csv'
    pd.DataFrame({'Course Name':['Python 101','Python 101','SQL 101'],
                  'Course Description':['intro python','intro python','learn SQL'],
                  'Skills':['Python','Python','SQL'],'Difficulty Level':['Beginner']*3,
                  'Course URL':['https://example.org']*3}).to_csv(p,index=False)
    catalog=load_course_catalog(p)
    assert len(catalog)==2
    assert list(catalog.columns)==['resource_id','title','description','topics','level','duration_minutes','popularity','url']

def test_oulad_adapter_join_and_early_window(tmp_path):
    p=tmp_path
    info=[]; clicks=[];assess=[];sa=[]
    for i in range(1,13):
        info.append(['AAA','2013J',i,'Fail' if i%3==0 else 'Pass'])
        clicks.extend([['AAA','2013J',i,10,7,1+i],['AAA','2013J',i,11,20,3+i],
                       ['AAA','2013J',i,11,90,100]])
        sa.append([i,100,70+i,12])
    pd.DataFrame(info,columns=['code_module','code_presentation','id_student','final_result']).to_csv(p/'studentInfo.csv',index=False)
    pd.DataFrame(clicks,columns=['code_module','code_presentation','id_student','id_site','date','sum_click']).to_csv(p/'studentVle.csv',index=False)
    pd.DataFrame([['AAA','2013J',10,'quiz'],['AAA','2013J',11,'forumng']],columns=['code_module','code_presentation','id_site','activity_type']).to_csv(p/'vle.csv',index=False)
    pd.DataFrame([['AAA','2013J',100,15]],columns=['code_module','code_presentation','id_assessment','date']).to_csv(p/'assessments.csv',index=False)
    pd.DataFrame(sa,columns=['id_student','id_assessment','score','date_submitted']).to_csv(p/'studentAssessment.csv',index=False)
    b=load_oulad(p,max_students=12,days=56)
    assert len(b.students)==12 and b.source=='REAL OULAD'
    assert b.students.total_clicks.max()<100
    assert b.interactions.resource_id.nunique()==2
    assert b.students.early_assessment_score.notna().all()
    mined=run_mining(b.students,b.events)
    assert len(mined['features'])==12
