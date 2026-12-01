"""v1.3.0 screen 2 acceptance tests. Isolated DB in tmp_path, not user data."""
import pytest
from fastapi.testclient import TestClient
from backend import db
from backend.main import app

@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(db,'DB_PATH',tmp_path/'screen2.db')
    with TestClient(app) as client:yield client

def register(c,mail):
    res=c.post('/api/auth/register',json={'email':mail,'password':'MyPassword123!','name':'Student'})
    assert res.status_code==200,res.text
    return {'Authorization':'Bearer '+res.json()['access_token']}

def sub(c,h,name='Data Mining'):
    r=c.post('/api/subjects',headers=h,json={'name':name,'code':name[:3].upper()});assert r.status_code==200,r.text
    return r.json()['id']

def upload(c,h,sid,name,content,kind='lecture'):
    return c.post('/api/documents/upload',headers=h,data={'subject_id':sid,'document_type':kind},
                  files={'file':(name,content,'text/markdown')})

def test_review_each_suggestion_edit_or_reject_without_auto_topics(c):
    h=register(c,'review@example.test');sid=sub(c,h)
    r=upload(c,h,sid,'syllabus.md',b'# Week 1: Clustering Basics\nTopics here.\n# Week 2: Dimensionality Reduction\nOther things.','syllabus')
    assert r.status_code==200,r.text
    did=r.json()['id'];proposals=c.get(f'/api/documents/{did}/suggestions',headers=h).json()
    assert len(proposals)==2
    assert c.get(f'/api/subjects/{sid}/topics',headers=h).json()==[]
    approve=c.post('/api/topic-suggestions/'+proposals[0]['id']+'/review',headers=h,json={'action':'approve','title':'Clustering'})
    assert approve.status_code==200,approve.text
    reject=c.post('/api/topic-suggestions/'+proposals[1]['id']+'/review',headers=h,json={'action':'reject'})
    assert reject.status_code==200,reject.text
    assert len(c.get(f'/api/subjects/{sid}/topics',headers=h).json())==1
    assert c.get(f'/api/documents/{did}/suggestions',headers=h).json()==[]
    assert c.post('/api/topic-suggestions/'+proposals[0]['id']+'/review',headers=h,json={'action':'approve'}).status_code==409
    overview=c.get(f'/api/subjects/{sid}/overview',headers=h)
    assert overview.status_code==200,overview.text
    assert overview.json()['syllabus']['confirmed_topics']==1


def test_versions_explicit_latest_active_and_permanent_delete(c):
    h=register(c,'versions@example.test');sid=sub(c,h)
    doc=upload(c,h,sid,'lesson.md',b'# Lesson\nClustering is useful.').json()
    d1=doc['id'];assert doc['version']==1
    dup=upload(c,h,sid,'lesson.md',b'# Lesson\nNew content')
    assert dup.status_code==409
    ver=c.post(f'/api/documents/{d1}/versions',headers=h,files={'file':('lesson_updated.md',b'# New lesson\nSecond version','text/markdown')})
    assert ver.status_code==200,ver.text
    assert ver.json()['version']==2
    latest=c.get(f'/api/documents?subject_id={sid}',headers=h).json()
    assert len(latest)==1 and latest[0]['id']==ver.json()['id']
    versions=c.get(f'/api/documents/{d1}/versions',headers=h).json()
    assert [v['version'] for v in versions]==[2,1]
    source=c.post('/api/documents/'+d1+'/secure-link',headers=h).json()['url']
    assert c.get(source).status_code==200
    deleted=c.delete('/api/documents/'+ver.json()['id'],headers=h)
    assert deleted.status_code==200,deleted.text
    assert deleted.json()['deleted_versions']==2
    assert c.get(source).status_code==403
    assert c.get(f'/api/documents/{d1}/versions',headers=h).status_code==404


def test_assignment_upload_creates_single_unestimated_linked_task(c):
    h=register(c,'assignment@example.test');sid=sub(c,h)
    doc=upload(c,h,sid,'Assignment2.md',b'# Assignment 2\nWrite an Apriori report.','assignment')
    assert doc.status_code==200,doc.text
    j=doc.json();assert j['linked_task_id'] and j['needs_details']
    tid=j['linked_task_id']
    tasks=c.get(f'/api/planner/tasks?subject_id={sid}',headers=h).json()
    assert len(tasks)==1
    assert tasks[0]['task_type']=='assignment' and tasks[0]['needs_details']
    assert tasks[0]['due_date'] is None and tasks[0]['estimated_minutes'] is None
    assert tasks[0]['suggested_minutes'] is None
    plan=c.get(f'/api/planner/plan?subject_id={sid}',headers=h).json()
    assert not any(x.get('task_id')==tid for x in plan['suggestions'])
    v=c.post('/api/documents/'+j['id']+'/versions',headers=h,files={'file':('Update.md',b'# Assignment 2\nRevised instructions','text/markdown')})
    assert v.status_code==200,v.text
    assert v.json()['linked_task_id']==tid
    assert len(c.get(f'/api/planner/tasks?subject_id={sid}',headers=h).json())==1
    assert c.patch('/api/planner/tasks/'+tid,headers=h,json={'due_date':'2026-12-10','planned_minutes':90}).status_code==200
    task=c.get('/api/planner/tasks/'+tid,headers=h).json()
    assert not task['needs_details'] and task['planned_minutes']==90
    assert c.delete('/api/documents/'+j['id'],headers=h).status_code==200
    assert c.get('/api/planner/tasks/'+tid,headers=h).status_code==200


def test_topic_edit_remove_keeps_attempt_history_and_future_scope(c):
    h=register(c,'topics@example.test');sid=sub(c,h)
    tid=c.post(f'/api/subjects/{sid}/topics',headers=h,json={'name':'Association Rules'}).json()['id']
    edit=c.patch(f'/api/topics/{tid}',headers=h,json={'name':'Apriori and Association Rules','description':'Lift and confidence','sort_order':2})
    assert edit.status_code==200,edit.text
    archived=c.delete('/api/topics/'+tid,headers=h)
    assert archived.status_code==200,archived.text
    assert c.get(f'/api/subjects/{sid}/topics',headers=h).json()==[]
    assert c.post('/api/quiz/start',headers=h,json={'subject_id':sid,'topic_ids':[tid]}).status_code==422
    assert c.delete('/api/topics/'+tid,headers=h).status_code==404


def test_owner_scope_and_profile_empty_vs_evidence(c):
    alice=register(c,'alice1@example.test');bob=register(c,'bob1@example.test')
    sid=sub(c,alice);other=sub(c,bob,'Algorithms')
    assert c.get(f'/api/subjects/{sid}/overview',headers=bob).status_code==404
    p=c.get('/api/learning-profile?subject_id='+sid,headers=alice)
    assert p.status_code==200,p.text
    assert p.json()['academic_risk']['label']=='insufficient_data'
    assert p.json()['quiz']['average_score_pct'] is None
    assert c.get('/api/learning-profile?subject_id='+other,headers=alice).status_code==404
    doc=upload(c,alice,sid,'a.md',b'# Chapter 1\nKnowledge is useful.')
    assert doc.status_code==200
    did=doc.json()['id']
    assert c.delete('/api/documents/'+did,headers=bob).status_code==404
    assert c.post('/api/documents/'+did+'/versions',headers=bob,files={'file':('b.md',b'hello','text/markdown')}).status_code==404


def test_migration_idempotent_and_preserves_existing_rows(c):
    h=register(c,'migrate@example.test');sid=sub(c,h)
    tid=c.post(f'/api/subjects/{sid}/topics',headers=h,json={'name':'PCA'}).json()['id']
    with db.connection() as con:
        before=con.execute('SELECT COUNT(*) FROM subjects').fetchone()[0]
    db.init();db.init()
    assert c.get(f'/api/subjects/{sid}/topics',headers=h).json()[0]['id']==tid
    with db.connection() as con:
        assert con.execute('SELECT COUNT(*) FROM subjects').fetchone()[0]==before
        assert con.execute('SELECT COUNT(*) FROM assignment_document_tasks').fetchone()[0]==0


def test_v123_legacy_schema_migrates_without_losing_material(tmp_path,monkeypatch):
    """Simulate v1.2.3 documents and topics with their original column counts."""
    import sqlite3
    monkeypatch.setattr(db,'DB_PATH',tmp_path/'legacy.db')
    con=sqlite3.connect(db.DB_PATH)
    con.executescript('''
        CREATE TABLE users(id TEXT PRIMARY KEY,name TEXT,email TEXT,password_hash TEXT,timezone TEXT,created_at TEXT,is_demo INTEGER);
        CREATE TABLE subjects(id TEXT PRIMARY KEY,owner_id TEXT,name TEXT,code TEXT,created_at TEXT);
        CREATE TABLE topics(id TEXT PRIMARY KEY,owner_id TEXT,subject_id TEXT,name TEXT,description TEXT,sort_order INTEGER);
        CREATE TABLE documents(id TEXT PRIMARY KEY,owner_id TEXT,subject_id TEXT,title TEXT,document_type TEXT,version INTEGER,stored_path TEXT,render_path TEXT,processing_status TEXT,created_at TEXT,provenance TEXT);
        INSERT INTO users VALUES('u','Student','s@example.test','hash','UTC','2026',0);
        INSERT INTO subjects VALUES('s','u','Data Mining','DM','2026');
        INSERT INTO topics VALUES('t','u','s','Apriori','Support and confidence',1);
        INSERT INTO documents VALUES('d1','u','s','slides.md','md',1,'data/private/u/d1.md',NULL,'processed','2026-01','student_upload');
        INSERT INTO documents VALUES('d2','u','s','slides.md','md',2,'data/private/u/d2.md',NULL,'processed','2026-02','student_upload');
    ''')
    con.commit();con.close()
    db.init()
    with db.connection() as c:
        assert c.execute('SELECT COUNT(*) FROM topics').fetchone()[0]==1
        assert c.execute('SELECT COUNT(*) FROM documents').fetchone()[0]==2
        groups=c.execute('SELECT DISTINCT document_group_id FROM documents').fetchall()
        assert len(groups)==1 and groups[0][0]
        assert c.execute('SELECT archived_at,chapter FROM topics WHERE id=?',('t',)).fetchone()['chapter']==''
    db.init()
    with db.connection() as c:
        assert c.execute('SELECT COUNT(*) FROM documents').fetchone()[0]==2
        assert c.execute('SELECT COUNT(*) FROM assignment_document_tasks').fetchone()[0]==0


def test_package1_full_upload_profile_planner_journey(c):
    from datetime import date, timedelta
    h=register(c,'journey1@example.test');sid=sub(c,h)
    tid=c.post(f'/api/subjects/{sid}/topics',headers=h,json={'name':'Apriori'}).json()['id']
    lecture=upload(c,h,sid,'lecture.md',b'# Apriori lecture\nApriori support and confidence explained.')
    assert lecture.status_code==200,lecture.text
    overview=c.get(f'/api/subjects/{sid}/overview',headers=h).json()
    assert overview['syllabus']['coverage_pct']==100
    assignment=upload(c,h,sid,'homework.md',b'# Homework\nWrite the homework report.','assignment').json()
    task=assignment['linked_task_id']
    tomorrow=(date.today()+timedelta(days=1)).isoformat()
    assert c.patch('/api/planner/tasks/'+task,headers=h,json={'due_date':tomorrow,'planned_minutes':35}).status_code==200
    plan=c.get('/api/planner/plan?subject_id='+sid,headers=h).json()
    assert any(x.get('task_id')==task for x in plan['suggestions'])
    assert sum(x['recommended_block_minutes'] for x in plan['suggestions'])<=plan['remaining_capacity_minutes']
    profile=c.get('/api/learning-profile?subject_id='+sid,headers=h).json()
    assert profile['tasks']['total']==1 and profile['quiz']['average_score_pct'] is None
    assert c.patch('/api/planner/tasks/'+task,headers=h,json={'status':'completed'}).status_code==200
    profile=c.get('/api/learning-profile?subject_id='+sid,headers=h).json()
    assert profile['tasks']['completed']==1
    assert c.delete('/api/documents/'+lecture.json()['id'],headers=h).status_code==200
    assert c.get(f'/api/subjects/{sid}/overview',headers=h).json()['syllabus']['coverage_pct']==0
    assert c.get('/api/planner/tasks/'+task,headers=h).status_code==200
