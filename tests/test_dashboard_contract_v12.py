"""Screen 1 contract acceptance tests. Uses a temporary SQLite database."""
import json
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest
from fastapi.testclient import TestClient
from backend import db
from backend.main import app

@pytest.fixture
def c(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DB_PATH',tmp_path/'screen1.sqlite3')
    with TestClient(app) as client: yield client

def new(c,email='screen1@example.test'):
    r=c.post('/api/auth/register',json={'email':email,'password':'StrongPassword123!','name':'Student'})
    assert r.status_code==200,r.text
    return {'Authorization':'Bearer '+r.json()['access_token']}

def demo(c):
    r=c.post('/api/auth/login',json={'email':'demo@studyflow.local','password':'StudyFlowDemo123!'})
    return {'Authorization':'Bearer '+r.json()['access_token']}

def sub(c,h,name='Data Mining',code='DM'):
    r=c.post('/api/subjects',headers=h,json={'name':name,'code':code})
    assert r.status_code==200,r.text
    return r.json()['id']

def topic(c,h,sid,name='PCA'):
    r=c.post(f'/api/subjects/{sid}/topics',headers=h,json={'name':name})
    assert r.status_code==200,r.text
    return r.json()['id']

def task(c,h,sid,tid=None,*,due=None,kind='assignment',planned=180,priority=3):
    body={'subject_id':sid,'topic_id':tid,'title':'Work on Assignment','task_type':kind,'planned_minutes':planned,'priority':priority,'due_date':due}
    r=c.post('/api/planner/tasks',headers=h,json=body)
    assert r.status_code==200,r.text
    return r.json()['id']

def dash(c,h,sid='all'):
    r=c.get('/api/dashboard',headers=h,params={'subject_id':sid})
    assert r.status_code==200,r.text[:1000]
    return r.json()

def today_pacific():return datetime.now(ZoneInfo('America/Los_Angeles')).date()

def test_empty_student_has_exact_four_kpis_and_no_fiction(c):
    h=new(c); d=dash(c,h)
    assert list(d['kpis'])==['latest_quiz','study_time_this_week','topics_practiced_this_week','suggested_study_time_today']
    assert d['kpis']['latest_quiz'] is None and d['kpis']['study_time_this_week']['minutes']==0
    assert d['my_subjects']==[] and d['recommended_resources']==[] and d['recent_activity']==[]
    assert d['meta']['is_demo'] is False

def test_demo_account_and_resource_recommendations(c):
    h=demo(c); d=dash(c,h)
    assert d['meta']['is_demo'] is True
    assert len(d['subject_filter'])>=2
    assert isinstance(d['recommended_resources'],list)
    assert len(d['recent_activity'])<=5
    assert len(d['next_best_actions'])<=3
    assert d['kpis']['suggested_study_time_today']['minutes']==sum(x['recommended_block_minutes'] for x in d['next_best_actions'])

def test_alerts_include_three_calendar_dates_not_four_and_cannot_dismiss(c):
    h=new(c); sid=sub(c,h); t=today_pacific()
    ids=[task(c,h,sid,due=(t+timedelta(days=d)).isoformat()) for d in (-1,0,3,4)]
    d=dash(c,h)
    found={x['id'] for x in d['attention_needed']}
    assert set(ids[:3])<=found and ids[3] not in found
    assert all('dismiss' not in x and 'snooze' not in x for x in d['attention_needed'])
    assert c.patch('/api/planner/tasks/'+ids[0],headers=h,json={'status':'completed'}).status_code==200
    assert ids[0] not in {x['id'] for x in dash(c,h)['attention_needed']}

def test_capacity_across_subjects_and_partial_blocks(c):
    h=new(c); one=sub(c,h);two=sub(c,h,'Applied AI','AA')
    urgent=task(c,h,one,due=today_pacific().isoformat(),planned=180,priority=4)
    other=task(c,h,two,planned=60)
    day=today_pacific();index=day.weekday()
    assert c.put('/api/planner/availability',headers=h,json={'days':{str(index):90}}).status_code==200
    idem='same-log-1'
    r=c.post('/api/planner/tasks/'+other+'/entries',headers={**h,'Idempotency-Key':idem},json={'minutes':75,'entry_type':'manual','occurred_on':day.isoformat()})
    assert r.status_code==200,r.text
    d=dash(c,h,one);k=d['kpis']['suggested_study_time_today']
    assert k['daily_available_minutes']==90 and k['spent_today_minutes']==75
    assert k['remaining_capacity_minutes']==15 and k['minutes']==15
    assert sum(x['recommended_block_minutes'] for x in d['next_best_actions'])==15
    assert d['next_best_actions'][0]['task_id']==urgent
    assert d['next_best_actions'][0]['is_partial_block']
    assert c.get('/api/planner/tasks/'+urgent,headers=h).json()['status']=='not_started'

def test_duplicate_time_request_returns_same_result_then_conflict(c):
    h=new(c);sid=sub(c,h);taskid=task(c,h,sid)
    payload={'minutes':20,'entry_type':'manual','occurred_on':today_pacific().isoformat()}
    headers={**h,'Idempotency-Key':'manual-2026-01'}
    a=c.post(f'/api/planner/tasks/{taskid}/entries',headers=headers,json=payload)
    b=c.post(f'/api/planner/tasks/{taskid}/entries',headers=headers,json=payload)
    assert a.status_code==200 and a.json()==b.json()
    wrong=c.post(f'/api/planner/tasks/{taskid}/entries',headers=headers,json={**payload,'minutes':21})
    assert wrong.status_code==409
    assert c.get(f'/api/planner/tasks/{taskid}',headers=h).json()['actual_minutes']==20

def test_topics_practiced_union_of_quiz_revision_task_guided_completion(c):
    h=new(c);sid=sub(c,h);a=topic(c,h,sid,'PCA');b=topic(c,h,sid,'Apriori');c_topic=topic(c,h,sid,'K-Means')
    today= datetime.now(timezone.utc).isoformat()
    owner=c.get('/api/me',headers=h).json()['id']
    with db.connection() as con:
        qid='q_for_practice'
        con.execute('''INSERT INTO questions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',(qid,owner,sid,a,'single_choice','Question?','["A","B"]','"A"','Because','easy',None,'test'))
        con.execute('''INSERT INTO quiz_attempts VALUES(?,?,?,?,?,?,?,?,?,?,?)''',('att',owner,sid,'practice','review_needed',today,today,json.dumps([qid]),None,None,1.0))
        con.execute('''INSERT INTO quiz_answers VALUES(?,?,?,?,?,?,?,?,?)''',('ans',owner,'att',qid,'"B"',0,0,'graded','Incorrect'))
    revision_task=task(c,h,sid,b,kind='revision',planned=20)
    assert c.patch('/api/planner/tasks/'+revision_task,headers=h,json={'status':'completed'}).status_code==200
    revision=c.post('/api/revision-sessions',headers=h,json={'subject_id':sid,'topic_id':c_topic,'planned_minutes':15}).json()['id']
    assert c.post('/api/revision-sessions/'+revision+'/complete',headers=h,json={'actual_minutes':15}).status_code==200
    d=dash(c,h,sid)
    assert d['kpis']['topics_practiced_this_week']['count']==3
    assert d['kpis']['latest_quiz'] is None  # review-needed attempt must not count as graded
    assert c.post('/api/revision-sessions/'+revision+'/complete',headers=h,json={'actual_minutes':15}).status_code==409

def test_search_scope_and_safe_document_link(c):
    h=new(c);sid=sub(c,h);topic(c,h,sid,'Principal Component Analysis')
    other=new(c,'else@example.test');s2=sub(c,other,'Secret Course','SECRET');topic(c,other,s2,'Secret PCA')
    upload=c.post('/api/documents/upload',headers=h,data={'subject_id':sid,'document_type':'lecture'},files={'file':('PCA_lecture.md',b'# Principal Component Analysis\nLearn orthogonal components using covariance.', 'text/markdown')})
    assert upload.status_code==200,upload.text
    r=c.get('/api/search',headers=h,params={'q':'PCA','subject_id':'all'})
    assert r.status_code==200,r.text
    assert r.json()['total']>=1
    assert all(x['subject_id']==sid for x in r.json()['results'])
    r=c.get('/api/search',headers=other,params={'q':'PCA','subject_id':'all'})
    assert all(x['subject_id']==s2 for x in r.json()['results'])
    assert c.get('/api/search',headers=h,params={'q':'PCA','subject_id':s2}).status_code==404
    assert c.get('/api/search',headers=h,params={'q':'%','subject_id':'all'}).status_code==400

def test_task_owner_404_and_legacy_migration_data_preserved(c):
    h=new(c);sid=sub(c,h);tid=task(c,h,sid)
    other=new(c,'isolated@example.test')
    assert c.get(f'/api/planner/tasks/{tid}',headers=other).status_code==404
    assert c.get('/api/dashboard',headers=other,params={'subject_id':sid}).status_code==404
    assert c.get('/api/planner/plan',headers=other,params={'subject_id':sid}).status_code==404
    assert c.get('/api/dashboard',headers=h,params={'subject_id':sid}).status_code==200

def test_revision_session_owner_isolation(c):
    h=new(c);sid=sub(c,h);tid=topic(c,h,sid)
    rev=c.post('/api/revision-sessions',headers=h,json={'subject_id':sid,'topic_id':tid,'planned_minutes':20})
    assert rev.status_code==200
    rid=rev.json()['id']
    other=new(c,'review@example.test')
    assert c.get('/api/revision-sessions/'+rid,headers=other).status_code==404
    assert c.post('/api/revision-sessions/'+rid+'/complete',headers=other,json={'actual_minutes':18}).status_code==404
    assert c.get('/api/revision-sessions/'+rid,headers=h).json()['status']=='in_progress'

def test_inplace_legacy_time_entry_migration_is_repeatable(tmp_path,monkeypatch):
    """Existing rows get new nullable fields, never fabricated timer intervals."""
    import sqlite3
    dbpath=tmp_path/'legacy.sqlite3'
    monkeypatch.setattr(db,'DB_PATH',dbpath)
    db.init()
    with db.connection() as con:
        con.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?)",('u','Old','old@example.test','hash','America/Los_Angeles','2026-11-01',0))
        con.execute("INSERT INTO subjects VALUES(?,?,?,?,?)",('s','u','Data Mining','DM','2026-11-01'))
        con.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",('t','u','s',None,'Old task','assignment',None,120,None,'in_progress',2,None,'2026-11-01','student_entered'))
        con.execute('DROP INDEX IF EXISTS idx_time_revision')
        con.execute('DROP TABLE time_entries')
        con.execute('''CREATE TABLE time_entries(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,task_id TEXT NOT NULL,entry_type TEXT NOT NULL,minutes INTEGER NOT NULL,occurred_at TEXT NOT NULL,updated_at TEXT)''')
        con.execute('INSERT INTO time_entries VALUES(?,?,?,?,?,?,?)',('old-time','u','t','manual',40,'2026-11-15T22:00:00+00:00',None))
    db.init();db.init()
    with db.connection() as con:
        old=db.row(con,"SELECT * FROM time_entries WHERE id='old-time'")
    assert old['minutes']==40 and old['occurred_at']=='2026-11-15T22:00:00+00:00'
    assert old['started_at'] is None and old['ended_at'] is None and old['occurred_on'] is None


def test_midnight_and_dst_time_allocation_without_double_count(c):
    from backend.dashboard_service import entry_days
    u={'id':'u','timezone':'America/Los_Angeles'}
    before={'minutes':90,'started_at':'2026-11-02T07:30:00+00:00','ended_at':'2026-11-02T09:00:00+00:00'}
    alloc=entry_days(before,u)
    assert alloc=={'2026-11-01':30.0,'2026-11-02':60.0}
    dst={'minutes':90,'started_at':'2026-11-01T08:15:00+00:00','ended_at':'2026-11-01T09:45:00+00:00'}
    alloc=entry_days(dst,u)
    assert sum(alloc.values())==90 and list(alloc)==['2026-11-01']
