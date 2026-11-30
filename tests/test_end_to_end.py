"""API acceptance tests; temp DB, never changes user's saved application data."""
import pytest
from fastapi.testclient import TestClient
from backend import db
from backend.main import app

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DB_PATH',tmp_path/'test.db')
    with TestClient(app) as c:yield c

def login(c):
    response=c.post('/api/auth/login',json={'email':'demo@studyflow.local','password':'StudyFlowDemo123!'})
    assert response.status_code==200,response.text
    return {'Authorization':'Bearer '+response.json()['access_token']}

def account(c,email='alice@example.test'):
    response=c.post('/api/auth/register',json={'email':email,'name':'Alice','password':'AlicePassword123!'})
    assert response.status_code==200,response.text
    return {'Authorization':'Bearer '+response.json()['access_token']}

def test_local_health_and_synthetic_demo(client):
    assert client.get('/api/health').json()['status']=='ok'
    h=login(client)
    subjects=client.get('/api/subjects',headers=h).json()
    assert subjects and subjects[0]['name']=='Data Mining'
    summary=client.get('/api/dashboard?subject_id=all',headers=h).json()
    assert summary['topics']>=12
    assert summary['syllabus_coverage']<=100
    assert summary['study_minutes']>0
    m=client.get('/api/journey?subject_id='+subjects[0]['id'],headers=h).json()['metrics']
    assert 0<=m['overall_progress']<=100
    assert 'assignments' in m and 'mastered' in m

def test_new_user_empty_and_private(client):
    demo=login(client)
    demo_sub=client.get('/api/subjects',headers=demo).json()[0]
    h=account(client)
    assert client.get('/api/subjects',headers=h).json()==[]
    assert client.get('/api/subjects/'+demo_sub['id']+'/topics',headers=h).status_code==404
    # No synthetic learning history unless the new student explicitly imports it.
    assert client.get('/api/dashboard',headers=h).json()['topics']==0
    own=client.post('/api/subjects',headers=h,json={'name':'Advanced Data Mining','code':'ADM'})
    assert own.status_code==200
    assert client.get('/api/subjects',headers=demo).json()[0]['id']!=own.json()['id']
    assert client.get('/api/planner/tasks',headers=h).json()==[]

def test_task_time_manual_and_timer_no_double_count(client):
    h=account(client,'timelog@example.test')
    sid=client.post('/api/subjects',headers=h,json={'name':'Data Mining','code':'DM'}).json()['id']
    tid=client.post('/api/planner/tasks',headers=h,json={'subject_id':sid,'title':'Complete assignment','planned_minutes':40,'task_type':'assignment'}).json()['id']
    a=client.post(f'/api/planner/tasks/{tid}/entries',headers=h,json={'minutes':30,'entry_type':'timer'});assert a.status_code==200
    b=client.post(f'/api/planner/tasks/{tid}/entries',headers=h,json={'minutes':20,'entry_type':'manual'});assert b.status_code==200
    data=client.get('/api/planner/analytics',headers=h).json()
    assert data['actual_minutes']==50
    assert client.get('/api/planner/tasks',headers=h).json()[0]['actual_minutes']==50
    client.patch('/api/planner/entries/'+b.json()['id'],headers=h,json={'minutes':25,'entry_type':'manual'})
    assert client.get('/api/planner/analytics',headers=h).json()['actual_minutes']==55
    assert client.patch('/api/planner/tasks/'+tid,headers=h,json={'status':'completed'}).status_code==200
    assert client.get('/api/planner/analytics',headers=h).json()['completed_count']==1

def test_mock_exam_hides_solutions_and_saves_answers(client):
    h=login(client);sid=client.get('/api/subjects',headers=h).json()[0]['id']
    start=client.post('/api/quiz/start',headers=h,json={'subject_id':sid,'mode':'mock_exam','count':3,'format':'single_choice'})
    assert start.status_code==200,start.text
    data=start.json();assert data['actual_count']==3
    assert all('correct' not in q and 'source' not in q and 'explanation' not in q for q in data['questions'])
    q=data['questions'][0]
    assert client.post('/api/quiz/attempts/'+data['attempt_id']+'/check',headers=h,json={'question_id':q['id'],'selected':'A'}).status_code==403
    review_before=client.get('/api/quiz/attempts/'+data['attempt_id'],headers=h).json()
    assert all('correct' not in item and 'explanation' not in item and 'source' not in item for item in review_before['questions'])
    submitted=client.post('/api/quiz/attempts/'+data['attempt_id']+'/submit',headers=h,json={'answers':{q['id']:'A'}})
    assert submitted.status_code==200
    review_after=client.get('/api/quiz/attempts/'+data['attempt_id'],headers=h).json()
    assert review_after['attempt']['status']=='submitted'
    assert all('correct' in x and 'explanation' in x for x in review_after['questions'])
    assert client.post('/api/quiz/attempts/'+data['attempt_id']+'/submit',headers=h,json={'answers':{}}).status_code==409

def test_source_links_are_owner_scoped_and_revoked(client):
    h=login(client);sid=client.get('/api/subjects',headers=h).json()[0]['id']
    doc=client.get('/api/documents?subject_id='+sid,headers=h).json()[0]
    link=client.post('/api/documents/'+doc['id']+'/secure-link?section=1',headers=h)
    assert link.status_code==200
    url=link.json()['url']
    assert client.get(url).status_code==200
    other=account(client,'bob@example.test')
    assert client.post('/api/documents/'+doc['id']+'/secure-link?section=1',headers=other).status_code==404
    assert client.get('/api/documents/'+doc['id']+'/sections',headers=other).status_code==404
    client.post('/api/logout',headers=h,json={})
    assert client.get(url).status_code==403

def test_upload_and_syllabus_topic_confirmation(client):
    h=account(client,'upload@example.test');sid=client.post('/api/subjects',headers=h,json={'name':'New Subject','code':'NS'}).json()['id']
    content=b'# Week 1: Association Rules\nSupport and confidence quantify rules.\n# Week 2: PCA\nDimensionality reduction selects principal components.\n'
    response=client.post('/api/documents/upload',headers=h,data={'subject_id':sid,'document_type':'syllabus'},files={'file':('syllabus.md',content,'text/markdown')})
    assert response.status_code==200,response.text
    docid=response.json()['id']
    suggestions=client.get('/api/documents/'+docid+'/suggestions',headers=h).json()
    assert len(suggestions)==2
    confirmed=client.post('/api/documents/'+docid+'/confirm-topics',headers=h,json={'ids':[x['id'] for x in suggestions]})
    assert confirmed.status_code==200
    topics=client.get('/api/subjects/'+sid+'/topics',headers=h).json()
    assert len(topics)==2
    assert all(x['mastery_label']=='Not Assessed' for x in topics)

def test_rag_no_invented_source_and_reminders_off(client):
    h=login(client);sid=client.get('/api/subjects',headers=h).json()[0]['id']
    result=client.post('/api/tutor/ask',headers=h,json={'subject_id':sid,'message':'Tell me about a wholly unrelated fictional purple planet'})
    assert result.status_code==200
    assert result.json()['mode']=='no_source' or result.json()['citations']
    settings=client.get('/api/settings',headers=h).json()
    assert not settings['email_opt_in']
    preview=client.get('/api/settings/email-preview',headers=h).json()
    assert preview['sent'] is False

def test_algorithm_lab_runs_actual_models(client):
    h=login(client)
    for cat,algo in [('dm','Apriori'),('dm','PCA'),('rs','Hybrid')]:
        r=client.get('/api/lab/experiment',headers=h,params={'category':cat,'algorithm':algo})
        assert r.status_code==200,r.text[:500]
        assert r.json()['type']=='synthetic_experiment'
        assert len(r.json()['metrics'])>0


def test_quiz_draft_resume_owner_and_submission(client):
    h=login(client)
    sid=client.get('/api/subjects',headers=h).json()[0]['id']
    started=client.post('/api/quiz/start',headers=h,json={'subject_id':sid,'mode':'mock_exam','format':'single_choice','count':3})
    assert started.status_code==200,started.text
    aid=started.json()['attempt_id']
    qid=started.json()['questions'][0]['id']
    assert not any('source' in q or 'correct' in q for q in started.json()['questions'])
    save=client.put('/api/quiz/attempts/'+aid+'/draft',headers=h,json={'answers':{qid:'B'}})
    assert save.status_code==200,save.text
    resumed=client.get('/api/quiz/attempts/'+aid+'/resume',headers=h)
    assert resumed.status_code==200,resumed.text
    assert resumed.json()['saved_answers']=={qid:'B'}
    assert not any('source' in q or 'correct' in q for q in resumed.json()['questions'])
    other=account(client,'second-resumer@example.test')
    assert client.get('/api/quiz/attempts/'+aid+'/resume',headers=other).status_code==404
    assert client.put('/api/quiz/attempts/'+aid+'/draft',headers=other,json={'answers':{qid:'A'}}).status_code==404
    submitted=client.post('/api/quiz/attempts/'+aid+'/submit',headers=h,json={'answers':{}})
    assert submitted.status_code==200,submitted.text
    detail=client.get('/api/quiz/attempts/'+aid,headers=h).json()
    assert detail['questions'][0]['selected']=='B'
    assert client.get('/api/quiz/attempts/'+aid+'/resume',headers=h).status_code==409
    assert client.put('/api/quiz/attempts/'+aid+'/draft',headers=h,json={'answers':{qid:'A'}}).status_code==409
    assert client.get('/api/privacy/export',headers=h).status_code==200


def test_subject_creation_and_session_scoping(client):
    account_header=account(client,'multi-sub@example.test')
    first=client.post('/api/subjects',headers=account_header,json={'name':'Applied AI','code':''})
    second=client.post('/api/subjects',headers=account_header,json={'name':'Recommender Systems','code':''})
    assert first.status_code==200,first.text
    assert second.status_code==200,second.text
    assert first.json()['code']!=second.json()['code']
    assert client.get('/api/subjects',headers=account_header).status_code==200
