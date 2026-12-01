"""The approved semester-project story across real app APIs, in isolated DBs."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import uuid

import pytest
from fastapi.testclient import TestClient
from backend import db
from backend.main import app


@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DB_PATH',tmp_path/'intelligence.db')
    with TestClient(app) as c:yield c


def signup(c, name):
    email=f'{name}@example.test'
    r=c.post('/api/auth/register',json={'email':email,'password':'SafePassword123!','name':name})
    assert r.status_code==200,r.text
    return {'Authorization':'Bearer '+r.json()['access_token']}


def subject(c,h):
    r=c.post('/api/subjects',headers=h,json={'name':'Data Mining','code':'DM'})
    assert r.status_code==200,r.text
    return r.json()['id']


def test_student_story_quiz_weakness_resources_study_and_progress(client):
    h=signup(client,'learner');sid=subject(client,h)
    names=['Apriori','K-Means','DBSCAN','PCA']
    ids=[]
    for n in names:
        r=client.post(f'/api/subjects/{sid}/topics',headers=h,json={'name':n,'description':f'Core data mining concepts and mathematical intuition for {n}. This exercise uses clear examples.'})
        assert r.status_code==200,r.text
        ids.append(r.json()['id'])
    data=b'# Week 1: Apriori\nApriori discovers itemsets using support.\n# Week 2: PCA\nPCA projects data into principal components.'
    upl=client.post('/api/documents/upload',headers=h,data={'subject_id':sid,'document_type':'lecture'},files={'file':('lecture.md',data,'text/markdown')})
    assert upl.status_code==200,upl.text
    start=client.get(f'/api/intelligence/summary?subject_id={sid}',headers=h)
    assert start.status_code==200,start.text
    before=start.json()
    assert before['academic_risk']['label']=='insufficient_data'
    assert before['performance_change']['status']=='insufficient_quiz_history'
    assert before['recommended_resources'] and before['recommended_resources'][0]['strategy']=='content_cold_start'
    # A genuine API quiz flow is used, rather than directly inserting fake scores.
    for i in range(4):
        st=client.post('/api/quiz/start',headers=h,json={'subject_id':sid,'topic_ids':[ids[0]],'count':1,'format':'single_choice'})
        assert st.status_code==200,st.text
        attempt=st.json()
        answer=client.post('/api/quiz/attempts/'+attempt['attempt_id']+'/submit',headers=h,
            json={'answers':{attempt['questions'][0]['id']:'Z'}})
        assert answer.status_code==200,answer.text
        assert answer.json()['score']==0
    after=client.get(f'/api/intelligence/summary?subject_id={sid}',headers=h).json()
    assert after['learning_profile']['quiz']['graded_quiz_attempts']==4
    assert after['weak_topics'][0]['name']=='Apriori'
    assert after['weak_topics'][0]['incorrect_answers']==4
    assert after['academic_risk']['label']=='attention'
    assert after['performance_change']['status']=='roughly_stable'
    assert any('incorrect graded answers' in x['reason'] for x in after['recommended_resources'])
    resource=after['recommended_resources'][0]
    recorded=client.post('/api/recommendations/exposures',headers=h,json={'resource_ids':[resource['id']],
        'surface':'learning_journey','request_id':'example-view-1234'})
    assert recorded.status_code==200,recorded.text
    assert recorded.json()['saved']==1
    repeat=client.post('/api/recommendations/exposures',headers=h,json={'resource_ids':[resource['id']],
        'surface':'learning_journey','request_id':'example-view-1234'})
    assert repeat.json()['saved']==0
    assert client.post(f"/api/recommendations/{resource['id']}/feedback",headers=h,json={'action':'helpful'}).status_code==200
    revised=client.get(f'/api/recommendations?subject_id={sid}',headers=h).json()
    chosen=next(x for x in revised if x['id']==resource['id'])
    assert chosen['signals']['feedback_bonus']>0
    assert 'previously saved' in chosen['reason']
    # Create a real revision task and log partial work. Completing a session
    # must not automatically mark the entire task complete.
    today=datetime.now(ZoneInfo('America/Los_Angeles')).date()
    assert client.put('/api/planner/availability',headers=h,json={'days':{str(today.weekday()):90}}).status_code==200
    task=client.post('/api/planner/tasks',headers=h,json={'subject_id':sid,'topic_id':ids[0],
        'title':'Revise Apriori','task_type':'revision','planned_minutes':70,
        'due_date':today.isoformat()})
    assert task.status_code==200,task.text
    tid=task.json()['id']
    plan=client.get(f'/api/planner/plan?subject_id={sid}',headers=h).json()
    assert plan['remaining_capacity_minutes']<=90
    assert any(x['task_id']==tid for x in plan['suggestions'])
    assert sum(x['recommended_block_minutes'] for x in plan['suggestions'])<=plan['remaining_capacity_minutes']
    entry=client.post(f'/api/planner/tasks/{tid}/entries',headers=h,json={'entry_type':'manual','minutes':20,'occurred_on':today.isoformat()})
    assert entry.status_code==200,entry.text
    last=client.get(f'/api/intelligence/summary?subject_id={sid}',headers=h).json()
    assert last['study_pattern']['recent_7_days_minutes']>=20
    assert last['capacity']['remaining_capacity_minutes']<=70
    assert client.get(f'/api/planner/tasks/{tid}',headers=h).json()['status']!='completed'
    assert client.get(f'/api/dashboard?subject_id={sid}',headers=h).status_code==200


def test_cold_start_and_owner_isolation(client):
    first=signup(client,'one');sid=subject(client,first)
    second=signup(client,'two');s2=subject(client,second)
    assert client.get('/api/intelligence/summary?subject_id='+sid,headers=second).status_code==404
    assert client.get('/api/intelligence/summary?subject_id='+s2,headers=first).status_code==404
    for h,s in [(first,sid),(second,s2)]:
        obj=client.get('/api/intelligence/summary?subject_id='+s,headers=h)
        assert obj.status_code==200
        assert obj.json()['academic_risk']['label']=='insufficient_data'
    with db.connection() as con:
        forbidden=con.execute("SELECT id FROM resources WHERE code='AI' LIMIT 1").fetchone()
    if forbidden:
        r=client.post('/api/recommendations/exposures',headers=first,json={'surface':'dashboard',
             'request_id':'forbidden-12345','resource_ids':[forbidden['id']]})
        assert r.status_code==403


def test_collaborative_model_only_when_same_catalog_has_enough_valid_activity(client):
    handlers=[]
    for i in range(4):
        h=signup(client,f'collab{i}');sid=subject(client,h);handlers.append((h,sid))
    initial=client.get(f'/api/recommendations?subject_id={handlers[0][1]}',headers=handlers[0][0]).json()
    assert initial and initial[0]['strategy']=='content_cold_start'
    with db.connection() as c:
        resources=[x['id'] for x in c.execute("SELECT id FROM resources WHERE code='DM' ORDER BY id LIMIT 8")]
    assert len(resources)>=6
    for i,(h,sid) in enumerate(handlers):
        for rid in resources[:5]:
            r=client.post(f'/api/recommendations/{rid}/feedback',headers=h,json={'action':'helpful' if i%2==0 else 'bookmark'})
            assert r.status_code==200,r.text
    later=client.get(f'/api/recommendations?subject_id={handlers[0][1]}',headers=handlers[0][0]).json()
    assert later and all(x['strategy']=='hybrid_content_svd' for x in later)
    assert all(0<=x['signals']['collaborative_score']<=1 for x in later)
    # Explicit dislike immediately overrides old positive and hides the resource.
    blocked=later[0]['id']
    assert client.post(f'/api/recommendations/{blocked}/feedback',headers=handlers[0][0],json={'action':'not_helpful'}).status_code==200
    assert blocked not in [r['id'] for r in client.get(f'/api/recommendations?subject_id={handlers[0][1]}',headers=handlers[0][0]).json()]
