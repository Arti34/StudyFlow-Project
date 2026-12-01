"""Imports a clearly labeled fictional demo into one account, never shares private data."""
import csv, json, shutil, uuid
from pathlib import Path
from datetime import datetime, timezone
from .db import ROOT,connection,row
DATA=ROOT/'synthetic'/'data'

def table(name):
    with (DATA/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def uid():return uuid.uuid4().hex

def stamp():return datetime.now(timezone.utc).isoformat()

def load_resources():
    with connection() as c:
        names={(r['subject_id'],r['topic_id']):r['topic_name'] for r in table('syllabus_topics')}
        for x in table('resource_catalog'):
            c.execute('INSERT OR IGNORE INTO resources VALUES(?,?,?,?,?,?,?,?,?)',(
                x['resource_id'],x['subject_id'],names.get((x['subject_id'],x['topic_id']),x['topic_id']),x['title'],x['description'],x['resource_type'],x['difficulty'],x['local_path'],'synthetic'))

def populate_account(owner,source_id='U001'):
    """Copies U001's 2026 fictional record data to the requesting account."""
    with connection() as c:
        if row(c,'SELECT id FROM subjects WHERE owner_id=? LIMIT 1',(owner,)):
            return False
        subject_code={s['subject_id']:s for s in table('subjects')}
        subjects={}
        for enr in table('enrollments'):
            if enr['student_id']!=source_id:continue
            old=enr['subject_id']; info=subject_code[old]; newid=uid()
            c.execute('INSERT INTO subjects VALUES(?,?,?,?,?)',(newid,owner,info['subject_name'],old,stamp()))
            subjects[old]=newid
        topics={}
        for x in table('syllabus_topics'):
            if x['subject_id'] not in subjects:continue
            new_id=uid(); topics[x['topic_id']]=new_id
            c.execute('INSERT INTO topics(id,owner_id,subject_id,name,description,sort_order) VALUES(?,?,?,?,?,?)',(new_id,owner,subjects[x['subject_id']],x['topic_name'],x['topic_description'],int(x['sort_order'])))
        documents={}
        private=ROOT/'data'/'private'/owner
        private.mkdir(parents=True,exist_ok=True)
        for x in table('documents'):
            if x['owner_student_id']!=source_id or x['subject_id'] not in subjects:continue
            new_id=uid(); documents[x['document_id']]=new_id
            safe=private/(new_id+'.md'); shutil.copyfile(ROOT/'synthetic'/x['local_path'],safe)
            c.execute('INSERT INTO documents(id,owner_id,subject_id,title,document_type,version,stored_path,render_path,processing_status,created_at,provenance,document_group_id,upload_kind) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(
                new_id,owner,subjects[x['subject_id']],x['document_title'],'md',1,str(safe.relative_to(ROOT)),None,'processed',stamp(),'synthetic',new_id,'lecture'))
        sections={}
        for x in table('document_sections'):
            if x['document_id'] not in documents:continue
            new_id=uid(); sections[(x['document_id'],x['section_number'])]=new_id
            c.execute('INSERT INTO sections VALUES(?,?,?,?,?,?,?)',(new_id,owner,documents[x['document_id']],topics.get(x['topic_id']),int(x['section_number']),x['heading'],x['text_excerpt']))
        questions={}
        for x in table('questions'):
            if x['subject_id'] not in subjects:continue
            qid=uid(); questions[x['question_id']]=qid
            section=None
            # Find source evidence for this topic in the current student's demo documents.
            if x['topic_id'] in topics:
                res=c.execute('SELECT s.id FROM sections s JOIN documents d ON d.id=s.document_id WHERE d.owner_id=? AND s.topic_id=? LIMIT 1',(owner,topics[x['topic_id']])).fetchone()
                if res:section=res['id']
            c.execute('INSERT INTO questions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(qid,owner,subjects[x['subject_id']],topics.get(x['topic_id']),'single_choice',x['question_text'],json.dumps([x['option_a'],x['option_b'],x['option_c'],x['option_d']]),json.dumps(x['correct_option']),x['explanation'],x['difficulty'],section,'synthetic_curated'))
        attempts={}
        for x in table('quiz_attempts'):
            if x['student_id']!=source_id or x['subject_id'] not in subjects:continue
            aid=uid();attempts[x['attempt_id']]=aid
            c.execute('INSERT INTO quiz_attempts VALUES(?,?,?,?,?,?,?,?,?,?,?)',(aid,owner,subjects[x['subject_id']],x['mode'],'submitted',x['started_at'],x['submitted_at'],json.dumps([]),float(x['score_percent']),float(x['earned_points']),float(x['max_points'])))
        for x in table('quiz_answers'):
            if x['attempt_id'] not in attempts or x['question_id'] not in questions:continue
            c.execute('INSERT INTO quiz_answers VALUES(?,?,?,?,?,?,?,?,?)',(uid(),owner,attempts[x['attempt_id']],questions[x['question_id']],json.dumps(x['selected_option']),int(x['is_correct'].lower()=='true'),float(x['earned_points']),x['review_status'],x['feedback']))
        tasks={}
        for x in table('study_tasks'):
            if x['student_id']!=source_id or x['subject_id'] not in subjects:continue
            tid=uid();tasks[x['task_id']]=tid
            c.execute('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(
                tid,owner,subjects[x['subject_id']],topics.get(x['topic_id']),x['title'],x['task_type'],x['due_date'] or None,int(x['planned_minutes']),int(x['estimated_minutes']) if x['estimated_minutes'] else None,x['status'],{'low':1,'medium':2,'high':3,'urgent':4}.get(x['priority'].lower(),2),x['completed_at'] or None,x['created_at'],'synthetic'))
        for x in table('study_sessions'):
            if x['student_id']!=source_id or x['task_id'] not in tasks:continue
            c.execute('INSERT INTO time_entries (id,owner_id,task_id,entry_type,minutes,occurred_at,updated_at) VALUES(?,?,?,?,?,?,?)',(uid(),owner,tasks[x['task_id']],x['entry_type'],int(x['actual_minutes']),x['started_at'],None))
        for x in table('weekly_availability'):
            if x['student_id']==source_id:
                c.execute('INSERT OR REPLACE INTO availability VALUES(?,?,?)',(owner,int(x['weekday']),int(x['available_minutes'])))
        for x in table('resource_interactions'):
            if x['student_id']==source_id:
                c.execute('INSERT OR IGNORE INTO interactions VALUES(?,?,?,?,?)',(uid(),owner,x['resource_id'],x['event_type'],x['event_at']))
    return True


def install_demo_quiz_bank(owner):
    """Install extra curated questions for the fictional demo, idempotently.

    Never add this question bank to actual student accounts: their questions
    must be supported by their own material, not the synthetic demonstration.
    """
    bank_path = DATA / 'extended_quiz_bank.json'
    if not bank_path.is_file():
        return 0
    entries = json.loads(bank_path.read_text(encoding='utf-8'))
    names = {x['topic_id']: x['topic_name'] for x in table('syllabus_topics')}
    added = 0
    with connection() as c:
        subjects = {s['code']: s['id'] for s in c.execute(
            'SELECT id,code FROM subjects WHERE owner_id=?', (owner,))}
        for entry in entries:
            code = entry['topic_id'].split('-')[0]
            sid = subjects.get(code)
            if not sid:
                continue
            match = c.execute(
                '''SELECT id FROM topics WHERE owner_id=? AND subject_id=?
                   AND name=? AND archived_at IS NULL''',
                (owner, sid, names[entry['topic_id']])).fetchone()
            if not match:
                continue
            if c.execute(
                '''SELECT 1 FROM questions WHERE owner_id=? AND question=?
                   AND provenance=? LIMIT 1''',
                (owner, entry['question'], entry['provenance'])).fetchone():
                continue
            section = c.execute(
                '''SELECT se.id FROM sections se JOIN documents d ON d.id=se.document_id
                   WHERE se.owner_id=? AND se.topic_id=? AND d.owner_id=?
                   AND NOT EXISTS(SELECT 1 FROM documents newer
                     WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version)
                   ORDER BY se.section_no LIMIT 1''',
                (owner, match['id'], owner)).fetchone()
            c.execute(
                '''INSERT INTO questions
                   (id,owner_id,subject_id,topic_id,kind,question,options_json,
                    correct_json,explanation,difficulty,section_id,provenance)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',
                (uid(), owner, sid, match['id'], entry['kind'], entry['question'],
                 json.dumps(entry['options']), json.dumps(entry['correct']),
                 entry['explanation'], 'introductory',
                 section['id'] if section else None, entry['provenance']))
            added += 1
    return added
