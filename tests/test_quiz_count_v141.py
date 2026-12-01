"""Regression: requested quiz length must equal the actual question count."""
import json
import pytest
from fastapi.testclient import TestClient
from backend import db
from backend.main import app
from backend.seed import install_demo_quiz_bank


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, 'DB_PATH', tmp_path/'isolated-quiz.db')
    with TestClient(app) as c:
        yield c


def demo(client):
    res = client.post('/api/auth/login', json={
        'email':'demo@studyflow.local', 'password':'StudyFlowDemo123!'})
    assert res.status_code == 200, res.text
    return {'Authorization':'Bearer '+res.json()['access_token']}


def subject(client, auth, code='DM'):
    return next(s for s in client.get('/api/subjects',headers=auth).json() if s['code']==code)


def start(client, auth, sid, count, **kwargs):
    return client.post('/api/quiz/start',headers=auth,json={
        'subject_id':sid,'count':count,'format':'single_choice',
        'mode':kwargs.pop('mode','practice'),**kwargs})


@pytest.mark.parametrize('count',[3,20])
@pytest.mark.parametrize('code',['DM','RS'])
def test_demo_requested_length_exact_across_subject(client, count, code):
    h=demo(client);sid=subject(client,h,code)['id']
    r=start(client,h,sid,count,mode='mock_exam')
    assert r.status_code==200,r.text
    data=r.json()
    assert data['requested_count']==data['actual_count']==len(data['questions'])==count
    assert len({q['id'] for q in data['questions']})==count
    assert all('correct' not in q and 'source' not in q for q in data['questions'])
    assert len({q['question'] for q in data['questions']})==count
    assert all(len(q['options'])==4 for q in data['questions'])
    assert client.get('/api/quiz/attempts/'+data['attempt_id']+'/resume',headers=h).json()['questions']
    for q in data['questions']:
        assert q['id'] and q['topic_id']


def test_single_demo_topic_has_three_questions_and_rejects_twenty(client):
    h=demo(client);sid=subject(client,h)['id']
    topic=client.get('/api/subjects/'+sid+'/topics',headers=h).json()[0]['id']
    r=start(client,h,sid,3,topic_ids=[topic])
    assert r.status_code==200,r.text
    assert len(r.json()['questions'])==3
    bad=start(client,h,sid,20,topic_ids=[topic])
    assert bad.status_code==422
    detail=bad.json()['detail']
    assert 'requested 20' in detail
    assert 'only 4' in detail
    assert 'No incomplete quiz was started' in detail


def test_private_student_insufficient_questions_error_does_not_create_attempt(client):
    auth=client.post('/api/auth/register',json={
        'email':'private-quiz@example.test','password':'secure-password-123',
        'name':'Private Quiz User'})
    assert auth.status_code==200
    h={'Authorization':'Bearer '+auth.json()['access_token']}
    sub=client.post('/api/subjects',headers=h,json={'name':'Data Mining','code':'DM'}).json()
    names=[('Apriori','Frequent itemsets and associations supported by transactions'),
           ('K-Means','Partition numerical data into K groups using squared distances'),
           ('PCA','Project centered data into orthogonal directions of high variance'),
           ('DBSCAN','Detect density-based groups including low-density noise points')]
    ids=[]
    for name,desc in names:
        r=client.post('/api/subjects/'+sub['id']+'/topics',headers=h,
                      json={'name':name,'description':desc})
        assert r.status_code==200,r.text
        ids.append(r.json()['id'])
    with db.connection() as c:
        before=c.execute('SELECT COUNT(*) FROM quiz_attempts WHERE owner_id=?',(
            auth.json()['student']['id'],)).fetchone()[0]
    err=start(client,h,sub['id'],3,topic_ids=[ids[0]])
    assert err.status_code==422,err.text
    assert 'only 1' in err.json()['detail']
    ok=start(client,h,sub['id'],3)
    assert ok.status_code==200,ok.text
    assert len(ok.json()['questions'])==3
    with db.connection() as c:
        after=c.execute('SELECT COUNT(*) FROM quiz_attempts WHERE owner_id=?',(
            auth.json()['student']['id'],)).fetchone()[0]
    assert after==before+1


def test_demo_question_bank_upgrade_idempotent_existing_attempt_history(client):
    h=demo(client);sid=subject(client,h)['id']
    first=start(client,h,sid,3).json()
    with db.connection() as c:
        owner=c.execute('SELECT owner_id FROM subjects WHERE id=?',(sid,)).fetchone()['owner_id']
        before=c.execute("SELECT COUNT(*) FROM questions WHERE owner_id=? AND provenance='synthetic_curated_v141'",(owner,)).fetchone()[0]
        assert before==36
    assert install_demo_quiz_bank(owner)==0
    with db.connection() as c:
        after=c.execute("SELECT COUNT(*) FROM questions WHERE owner_id=? AND provenance='synthetic_curated_v141'",(owner,)).fetchone()[0]
        attempt=c.execute('SELECT id FROM quiz_attempts WHERE id=?',(first['attempt_id'],)).fetchone()
        assert before==after==36
        assert attempt is not None


def test_twenty_answers_are_saved_and_graded(client):
    h=demo(client);sid=subject(client,h)['id']
    start_result=start(client,h,sid,20,mode='mock_exam').json()
    ids=[q['id'] for q in start_result['questions']]
    with db.connection() as c:
        correct={qid:json.loads(c.execute('SELECT correct_json FROM questions WHERE id=?',(qid,)).fetchone()[0]) for qid in ids}
    submit=client.post('/api/quiz/attempts/'+start_result['attempt_id']+'/submit',
                       headers=h,json={'answers':correct})
    assert submit.status_code==200,submit.text
    assert submit.json()['score']==100.0
    detail=client.get('/api/quiz/attempts/'+start_result['attempt_id'],headers=h).json()
    assert len(detail['questions'])==20
    assert len(set(q['id'] for q in detail['questions']))==20
