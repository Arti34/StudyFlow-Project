"""StudyFlow AI - local-first private student learning API.

No network, cloud key or paid provider required. Data from bundled fictional CSVs.
See README for security scope and limitations before exposing over a network.
"""
import os, json, uuid, secrets, hashlib, hmac, re, statistics, math, shutil, subprocess, tempfile, mimetypes, html, urllib.request
from pathlib import Path
from datetime import datetime, timezone, timedelta, date
from collections import Counter
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Header, Query, UploadFile, File, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .db import ROOT,connection,init,row,rows
from .seed import populate_account,load_resources,table,install_demo_quiz_bank
from .dashboard_service import dashboard_for, search_for, plan_for, time_totals, tz_for, local_dates
from .learning_profile import profile_for
from .intelligence import recommend_for, intelligence_summary

DEMO_EMAIL='demo@studyflow.local'
DEMO_PASSWORD='StudyFlowDemo123!'
NOW=lambda: datetime.now(timezone.utc).isoformat()
ID=lambda: uuid.uuid4().hex

def pw_hash(password:str)->str:
    salt=os.urandom(16)
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,280000)
    return f'pbkdf2_sha256$280000${salt.hex()}${digest.hex()}'

def pw_check(password:str,encoded:str)->bool:
    try:
        _,iterations,salt,digest=encoded.split('$')
        value=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),int(iterations))
        return hmac.compare_digest(value,bytes.fromhex(digest))
    except (ValueError,TypeError): return False

@asynccontextmanager
async def lifespan(app):
    init();load_resources()
    with connection() as c:
        demo=row(c,'SELECT id FROM users WHERE email=?',(DEMO_EMAIL,))
        if demo is None:
            did=ID();c.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?)',(did,'StudyFlow Demo',DEMO_EMAIL,pw_hash(DEMO_PASSWORD),'America/Los_Angeles',NOW(),1))
            c.execute('INSERT INTO settings(owner_id) VALUES(?)',(did,))
            demo={'id':did}
    populate_account(demo['id'])
    install_demo_quiz_bank(demo['id'])
    yield

app=FastAPI(title='StudyFlow AI Local API',version='1.4.1-smart-quiz-fix',lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_credentials=True,allow_methods=['GET','POST','PUT','PATCH','DELETE'],allow_headers=['Authorization','Content-Type'])

@app.exception_handler(HTTPException)
async def api_http_error(request:Request,exc:HTTPException):
    code={400:'BAD_REQUEST',401:'UNAUTHORIZED',403:'FORBIDDEN',404:'NOT_FOUND',409:'CONFLICT',422:'INVALID_INPUT'}.get(exc.status_code,'REQUEST_FAILED')
    message=exc.detail if isinstance(exc.detail,str) else 'Request failed'
    return JSONResponse(status_code=exc.status_code,content={'error':{'code':code,'message':message,'request_id':'req_'+ID()[:12]},'detail':message})


class Credentials(BaseModel):
    email:str
    password:str
    name:str='Student'
    timezone:str='America/Los_Angeles'
class SubjectIn(BaseModel):name:str=Field(min_length=2,max_length=90);code:str=Field(default='',max_length=20)
class TopicIn(BaseModel):name:str=Field(min_length=2,max_length=120);description:str='';chapter:str=Field(default='',max_length=100)
class QuizStart(BaseModel):subject_id:str;topic_ids:list[str]=[];count:int=Field(default=5,ge=1,le=30);mode:str='practice';format:str='single_choice';difficulty:str='mixed'
class QuizSubmit(BaseModel):answers:dict[str,object]
class QuizDraft(BaseModel):answers:dict[str,object]
class TaskIn(BaseModel):subject_id:str;topic_id:Optional[str]=None;title:str=Field(min_length=2,max_length=200);task_type:str='revision';planned_minutes:int=Field(default=30,ge=1,le=1440);due_date:Optional[str]=None;priority:int=Field(default=2,ge=1,le=4)
class TimeIn(BaseModel):
    minutes:int=Field(ge=1,le=1440)
    entry_type:str='manual'
    occurred_on:Optional[date]=None
    started_at:Optional[datetime]=None
    ended_at:Optional[datetime]=None
class AvailabilityIn(BaseModel):days:dict[str,int]
class TutorIn(BaseModel):subject_id:str;message:str=Field(min_length=2,max_length=2000);source_ids:list[str]=[];use_ollama:bool=False
class ChatNote(BaseModel):subject_id:str;title:str;content:str
class SettingsIn(BaseModel):name:str='';timezone:str='America/Los_Angeles';email_opt_in:bool=False;frequency:str='daily';send_time:str='08:00';quiet_start:str='22:00';quiet_end:str='07:00';daily_goal:int=90;revision_minutes:int=20;quiz_difficulty:str='mixed';learning_style:str='step_by_step'


def user_from_header(authorization:Optional[str]=Header(default=None))->dict:
    if not authorization or not authorization.lower().startswith('bearer '):raise HTTPException(401,'Sign in required')
    token=authorization.split(' ',1)[1]
    digest=hashlib.sha256(token.encode()).hexdigest()
    with connection() as c:
        u=row(c,'SELECT u.id,u.name,u.email,u.timezone,u.is_demo FROM auth_tokens t JOIN users u ON u.id=t.user_id WHERE t.token_hash=? AND t.expires_at>?',(digest,NOW()))
    if not u:raise HTTPException(401,'Session expired. Please sign in again')
    return u

def owned(c,table_name:str,id:str,owner:str):
    allowed={'subjects','topics','documents','sections','questions','quiz_attempts','tasks','time_entries','chats','notes'}
    if table_name not in allowed:raise ValueError('Invalid table')
    found=row(c,f'SELECT * FROM {table_name} WHERE id=? AND owner_id=?',(id,owner))
    if not found:raise HTTPException(404,'Not found')
    return found

def token_for(user_id):
    token=secrets.token_urlsafe(32)
    with connection() as c:
        c.execute('INSERT INTO auth_tokens VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),user_id,(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()))
    return token

def topic_mastered_count(owner_id,topic_id):
    with connection() as c:
        return c.execute('SELECT COUNT(DISTINCT a.attempt_id) FROM quiz_answers a JOIN questions q ON q.id=a.question_id WHERE a.owner_id=? AND q.topic_id=?',(owner_id,topic_id)).fetchone()[0]

def sorted_subject(c,subject_id,owner):
    if subject_id and subject_id!='all':owned(c,'subjects',subject_id,owner)
    return subject_id if subject_id not in (None,'all') else None

@app.get('/api/health')
def health():return {'status':'ok','app':'StudyFlow AI','cost':'no mandatory paid services','dataset':'synthetic demo with student-owned saved activity'}

@app.post('/api/auth/register')
def register(info:Credentials):
    email=info.email.strip().lower();name=info.name.strip()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email) or email.endswith('.invalid'):raise HTTPException(422,'Provide a valid email address')
    if len(info.password)<10 or len(info.password)>256:raise HTTPException(422,'Use a password of at least 10 characters')
    if not name or len(name)>100:raise HTTPException(422,'Enter your display name')
    with connection() as c:
        if row(c,'SELECT id FROM users WHERE email=?',(email,)):raise HTTPException(409,'Email already in use')
        new_id=ID()
        c.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?)',(new_id,name,email,pw_hash(info.password),info.timezone,NOW(),0))
        c.execute('INSERT INTO settings(owner_id) VALUES(?)',(new_id,))
        for d in range(7):c.execute('INSERT INTO availability VALUES(?,?,?)',(new_id,d,90))
    return {'access_token':token_for(new_id),'student':{'id':new_id,'name':name,'email':email,'is_demo':False}}

@app.post('/api/auth/login')
def login(info:Credentials):
    with connection() as c:
        u=row(c,'SELECT * FROM users WHERE email=?',(info.email.strip().lower(),))
    if not u or not pw_check(info.password,u['password_hash']):raise HTTPException(401,'Incorrect email or password')
    return {'access_token':token_for(u['id']),'student':{'id':u['id'],'name':u['name'],'email':u['email'],'is_demo':bool(u['is_demo'])}}

class PasswordChange(BaseModel):old_password:str;new_password:str
@app.post('/api/auth/change-password')
def change_password(info:PasswordChange,u=Depends(user_from_header),authorization:Optional[str]=Header(default=None)):
    if len(info.new_password)<10:raise HTTPException(422,'New password must be at least 10 characters')
    with connection() as c:
        record=row(c,'SELECT password_hash FROM users WHERE id=?',(u['id'],))
        if not pw_check(info.old_password,record['password_hash']):raise HTTPException(403,'Current password incorrect')
        c.execute('UPDATE users SET password_hash=? WHERE id=?',(pw_hash(info.new_password),u['id']))
        # Revoke all other sessions. Keep the current session for usability.
        c.execute('DELETE FROM auth_tokens WHERE user_id=? AND token_hash!=?',(u['id'],hashlib.sha256(authorization.split(' ',1)[1].encode()).hexdigest()))
    return {'ok':True}

@app.get('/api/me')
def me(u=Depends(user_from_header)):return u

@app.post('/api/logout')
def logout(authorization:Optional[str]=Header(default=None),u=Depends(user_from_header)):
    with connection() as c:c.execute('DELETE FROM auth_tokens WHERE token_hash=?',(hashlib.sha256(authorization.split(' ',1)[1].encode()).hexdigest(),))
    return {'ok':True}

@app.post('/api/demo/import')
def import_demo(u=Depends(user_from_header)):
    did=populate_account(u['id'])
    if not did:raise HTTPException(409,'Your account already has subjects; demo import must be into an empty account')
    return {'ok':True,'provenance':'synthetic','message':'Fictional sample learning activity imported only into this account'}

@app.get('/api/subjects')
def subjects(u=Depends(user_from_header)):
    with connection() as c:
        ss=rows(c,'SELECT s.*,(SELECT COUNT(*) FROM topics t WHERE t.subject_id=s.id AND t.archived_at IS NULL) topics,(SELECT COUNT(DISTINCT d.document_group_id) FROM documents d WHERE d.subject_id=s.id) documents FROM subjects s WHERE s.owner_id=? ORDER BY CASE WHEN s.code="DM" THEN 0 ELSE 1 END,s.name',(u['id'],))
    return ss

@app.post('/api/subjects')
def create_subject(info:SubjectIn,u=Depends(user_from_header)):
    sid=ID();code=(info.code.strip().upper() or re.sub(r'[^A-Z0-9]','',info.name.upper())[:12])
    with connection() as c:
        if row(c,'SELECT id FROM subjects WHERE owner_id=? AND code=?',(u['id'],code)):raise HTTPException(409,'Subject code already exists')
        c.execute('INSERT INTO subjects VALUES(?,?,?,?,?)',(sid,u['id'],info.name.strip(),code,NOW()))
    return {'id':sid,'name':info.name.strip(),'code':code}

@app.get('/api/subjects/{subject_id}/topics')
def get_topics(subject_id:str,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',subject_id,u['id'])
        results=rows(c,'''SELECT t.*,
           (SELECT COUNT(DISTINCT d.document_group_id) FROM sections se JOIN documents d ON d.id=se.document_id
              WHERE se.topic_id=t.id AND d.owner_id=t.owner_id AND d.processing_status IN ('processed','ready','text_only_slides')
              AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.owner_id=d.owner_id AND newer.document_group_id=d.document_group_id AND newer.version>d.version)) material_count,
           (SELECT COUNT(*) FROM quiz_answers a JOIN questions q ON a.question_id=q.id JOIN quiz_attempts qa ON qa.id=a.attempt_id WHERE q.topic_id=t.id AND a.owner_id=? AND qa.status IN ('submitted','review_needed')) attempts,
           (SELECT ROUND(100.0*SUM(CASE WHEN a.correct=1 THEN 1 ELSE 0 END)/NULLIF(COUNT(a.correct),0)) FROM quiz_answers a JOIN questions q ON a.question_id=q.id WHERE q.topic_id=t.id AND a.owner_id=?) correct_rate
           FROM topics t WHERE t.subject_id=? AND t.archived_at IS NULL ORDER BY t.sort_order,t.name''',(u['id'],u['id'],subject_id))
    for t in results:
        t['mastery_label']='Not Assessed' if not t['attempts'] else ('Mastered' if t['attempts']>=6 and (t['correct_rate'] or 0)>=80 and (topic_mastered_count(u['id'],t['id'])>=2) else 'In Progress')
    return results

@app.post('/api/subjects/{subject_id}/topics')
def create_topic(subject_id:str,info:TopicIn,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',subject_id,u['id'])
        if row(c,'SELECT id FROM topics WHERE subject_id=? AND LOWER(name)=LOWER(?)',(subject_id,info.name.strip())):raise HTTPException(409,'Topic already exists')
        tid=ID();n=c.execute('SELECT COUNT(*) FROM topics WHERE subject_id=?',(subject_id,)).fetchone()[0]
        c.execute('INSERT INTO topics(id,owner_id,subject_id,name,description,sort_order,chapter) VALUES(?,?,?,?,?,?,?)',(tid,u['id'],subject_id,info.name.strip(),info.description,n+1,info.chapter))
    return {'id':tid,'name':info.name}


class TopicPatch(BaseModel):
    name:Optional[str]=Field(default=None,min_length=2,max_length=120)
    description:Optional[str]=Field(default=None,max_length=5000)
    chapter:Optional[str]=Field(default=None,max_length=100)
    sort_order:Optional[int]=Field(default=None,ge=0,le=10000)

@app.patch('/api/topics/{topic_id}')
def edit_topic(topic_id:str,info:TopicPatch,u=Depends(user_from_header)):
    changes=info.model_dump(exclude_unset=True)
    with connection() as c:
        topic=owned(c,'topics',topic_id,u['id'])
        if topic['archived_at']:raise HTTPException(409,'Topic is no longer active')
        if 'name' in changes:
            changes['name']=changes['name'].strip()
            if row(c,'SELECT id FROM topics WHERE subject_id=? AND name=? COLLATE NOCASE AND id!=?',(topic['subject_id'],changes['name'],topic_id)):
                raise HTTPException(409,'Topic name already exists')
        for field,value in changes.items():
            c.execute(f'UPDATE topics SET {field}=? WHERE id=?',(value,topic_id))
    return {'id':topic_id,'updated':True,'changed_fields':list(changes)}

@app.delete('/api/topics/{topic_id}')
def remove_topic(topic_id:str,u=Depends(user_from_header)):
    # Soft-delete: historical quiz questions and study sessions retain original topic identity.
    with connection() as c:
        t=owned(c,'topics',topic_id,u['id'])
        if t['archived_at']:raise HTTPException(404,'Topic is no longer active')
        c.execute('UPDATE topics SET archived_at=? WHERE id=?',(NOW(),topic_id))
        c.execute('INSERT INTO audit_log VALUES(?,?,?,?,?,?,?,?)',(ID(),u['id'],'topic',topic_id,'archived_at',None,NOW(),NOW()))
    return {'id':topic_id,'removed_from_roadmap':True,'history_preserved':True}

class TopicOrder(BaseModel):topic_ids:list[str]
@app.put('/api/subjects/{subject_id}/topics/order')
def reorder_topics(subject_id:str,info:TopicOrder,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',subject_id,u['id'])
        valid=[r['id'] for r in rows(c,'SELECT id FROM topics WHERE owner_id=? AND subject_id=? AND archived_at IS NULL',(u['id'],subject_id))]
        if len(info.topic_ids)!=len(valid) or set(info.topic_ids)!=set(valid):raise HTTPException(422,'Include each active topic exactly once')
        for order,tid in enumerate(info.topic_ids,1):c.execute('UPDATE topics SET sort_order=? WHERE id=?',(order,tid))
    return {'subject_id':subject_id,'topic_ids':info.topic_ids}

@app.get('/api/learning-profile')
def learning_profile(subject_id:str='all',u=Depends(user_from_header)):
    with connection() as c:
        sid=sorted_subject(c,subject_id,u['id'])
        return profile_for(c,u,sid)

@app.get('/api/subjects/{subject_id}/overview')
def subject_overview(subject_id:str,u=Depends(user_from_header)):
    with connection() as c:
        subject=owned(c,'subjects',subject_id,u['id'])
        total=row(c,'SELECT COUNT(*) count FROM topics WHERE owner_id=? AND subject_id=? AND archived_at IS NULL',(u['id'],subject_id))['count']
        mapped=row(c,'''SELECT COUNT(DISTINCT t.id) count FROM topics t JOIN sections se ON se.topic_id=t.id
            JOIN documents d ON d.id=se.document_id AND d.owner_id=t.owner_id
            WHERE t.owner_id=? AND t.subject_id=? AND t.archived_at IS NULL
              AND d.processing_status IN ('processed','ready','text_only_slides')
              AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.owner_id=d.owner_id AND newer.document_group_id=d.document_group_id AND newer.version>d.version)''',(u['id'],subject_id))['count']
        docs=row(c,'SELECT COUNT(DISTINCT document_group_id) count FROM documents WHERE owner_id=? AND subject_id=?',(u['id'],subject_id))['count']
        task_count=row(c,"SELECT COUNT(*) count FROM tasks WHERE owner_id=? AND subject_id=? AND task_type='assignment'",(u['id'],subject_id))['count']
        profile=profile_for(c,u,subject_id)
        return {'subject':{'id':subject['id'],'name':subject['name'],'code':subject['code']},
            'syllabus':{'confirmed_topics':total,'mapped_topics':mapped,'coverage_pct':round(100*mapped/total) if total else None},
            'documents':{'active_document_families':docs},'assignments':{'total':task_count},
            'learning_profile':{'academic_risk':profile['academic_risk'],'weak_topics':[x for x in profile['topics'] if x['proficiency']=='needs_practice']}}

def time_totals_for_legacy(user,sub):
    with connection() as c:
        _,subdays=time_totals(c,user,sub)
        return subdays.values()

@app.get('/api/dashboard')
def dashboard(subject_id:str='all',u=Depends(user_from_header)):
    with connection() as c:
        sid=sorted_subject(c,subject_id,u['id'])
        result=dashboard_for(c,u,sid)
    # Reuse the same content ranker as other screens, but do not issue an extra UI request.
    resources=recommendations(subject_id=subject_id,limit=3,u=u)
    # Compatibility for existing non-Dashboard screens while they await their own review.
    with connection() as c:
        sub=sorted_subject(c,subject_id,u['id'])
        args=[u['id']]+([sub] if sub else [])
        suff=' AND subject_id=?' if sub else ''
        topics=rows(c,'SELECT id FROM topics WHERE owner_id=? AND archived_at IS NULL'+suff,args)
        docs=row(c,'SELECT COUNT(DISTINCT document_group_id) n FROM documents WHERE owner_id=?'+suff,args)['n']
        total_tasks=row(c,'SELECT COUNT(*) n FROM tasks WHERE owner_id=?'+suff,args)['n']
        complete=row(c,'SELECT COUNT(*) n FROM tasks WHERE owner_id=?'+suff+' AND status="completed"',args)['n']
        mapped=row(c,'''SELECT COUNT(DISTINCT tp.id) n FROM topics tp JOIN sections sec ON sec.topic_id=tp.id
            JOIN documents d ON d.id=sec.document_id AND d.owner_id=tp.owner_id
            WHERE tp.owner_id=? AND tp.archived_at IS NULL AND d.processing_status IN ('processed','ready','text_only_slides')
              AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version)'''+(' AND tp.subject_id=?' if sub else ''),args)['n']
        past_practice=row(c,'''SELECT COUNT(DISTINCT q.topic_id) n FROM quiz_answers a
            JOIN questions q ON q.id=a.question_id AND q.owner_id=a.owner_id
            JOIN topics t ON t.id=q.topic_id AND t.owner_id=a.owner_id AND t.archived_at IS NULL
            WHERE a.owner_id=? AND q.topic_id IS NOT NULL'''+(' AND q.subject_id=?' if sub else ''),args)['n']
        grade_history=rows(c,'''SELECT score FROM quiz_attempts WHERE owner_id=?'''+suff+''' AND status='submitted'
            AND score IS NOT NULL ORDER BY submitted_at DESC LIMIT 200''',args)
        older_tasks=rows(c,'''SELECT * FROM tasks WHERE owner_id=?'''+suff+'''
           AND status!='completed' ORDER BY due_date ASC,priority DESC LIMIT 6''',args)
    result.update({'topics':len(topics),'documents':docs,
        'syllabus_coverage':round(100*mapped/len(topics)) if topics else None,
        'practice_coverage':round(100*past_practice/len(topics)) if topics else None,
        'recent_quiz_average':round(statistics.mean(x['score'] for x in grade_history),1) if grade_history else None,
        'total_tasks':total_tasks,'completed_tasks':complete,'open_tasks':total_tasks-complete,
        'study_minutes':int(round(sum(time_totals_for_legacy(u,sub)))),'source':'saved records',
        'material_covered_topics':mapped,'practiced_topics':past_practice,'urgent_tasks':older_tasks})
    result['recommended_resources']=[{
       'id':r['id'],'kind':'internal_resource','subject_id':None,
       'title':r['title'],'estimated_minutes':r['estimated_minutes'],
       'why':r['reason'],'provenance':r['provenance'],
       'destination':{'screen':'resource-reader','subject_id':subject_id,'record_id':r['id']}}
       for r in resources]
    return result

@app.get('/api/search')
def global_search(q:str='',subject_id:str='all',limit:int=10,u=Depends(user_from_header)):
    if not 1<=limit<=20:raise HTTPException(422,'limit must be between 1 and 20')
    with connection() as c:
        sid=sorted_subject(c,subject_id,u['id'])
        try:return search_for(c,u,sid,q,limit)
        except ValueError as exc:raise HTTPException(400,str(exc))

# ---------- Source documents, syllabus extraction and private citation links ----------
def extract_sections(path:Path,ext:str):
    chunks=[]; rendered=None
    if ext=='.pdf':
        import fitz
        with fitz.open(path) as pdf:
            for i,page in enumerate(pdf):
                content=page.get_text(sort=True).strip()
                if content:chunks.append((i+1,f'Page {i+1}',content[:15000]))
        rendered=path
    elif ext=='.pptx':
        from pptx import Presentation
        prs=Presentation(str(path))
        for n,slide in enumerate(prs.slides,1):
            texts=[]
            for shape in slide.shapes:
                if shape.has_text_frame: texts.append(shape.text)
                if shape.has_table:
                    for r in shape.table.rows:
                        texts.extend(cell.text for cell in r.cells)
            text='\n'.join(t for t in texts if t.strip())
            if text.strip():chunks.append((n,f'Slide {n}',text[:15000]))
        soffice=shutil.which('soffice') or shutil.which('libreoffice')
        if soffice:
            try:
                subprocess.run([soffice,'-env:UserInstallation=file:///tmp/studyflow_lo_'+ID(), '--headless','--convert-to','pdf','--outdir',str(path.parent),str(path)],check=True,timeout=120,capture_output=True)
                found=path.with_suffix('.pdf')
                if found.exists():rendered=found
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired):pass
    elif ext=='.docx':
        from docx import Document
        doc=Document(path)
        paragraphs=[p.text for p in doc.paragraphs if p.text.strip()]
        # Word paragraphs aren't PDF pages; references use numbered text sections.
        for n in range(0,len(paragraphs),12):chunks.append((n//12+1,f'Paragraphs {n+1}-{min(len(paragraphs),n+12)}','\n'.join(paragraphs[n:n+12])[:15000]))
    elif ext in {'.md','.txt'}:
        text=path.read_text(encoding='utf-8-sig',errors='replace')
        groups=[];active=[]
        for line in text.splitlines():
            if line.lstrip().startswith('# ') and active:
                groups.append('\n'.join(active));active=[]
            active.append(line)
        if active:groups.append('\n'.join(active))
        if len(groups)==1 and len(groups[0])>16000:
            groups=[groups[0][i:i+12000] for i in range(0,len(groups[0]),12000)]
        for n,part in enumerate(groups,1):
            if part.strip():chunks.append((n,part.splitlines()[0][:110],part[:15000]))
    else:raise HTTPException(422,'Supported files: .pdf, .pptx, .docx, .md, .txt')
    return chunks,rendered

def suggestions_from_text(raw_sections):
    found=[]
    for _,_,body in raw_sections:
        for line in body.splitlines()[:240]:
            line=line.strip(' #\t-•*')
            # Only clear syllabus-looking patterns to avoid claiming arbitrary lines are course topics.
            match=re.match(r'(?i)^(?:week\s*\d+\s*[:.\-]|unit\s*\d+\s*[:.\-]|topic\s*\d+\s*[:.\-]|\d{1,2}[.)]\s+)(.{4,95})$',line)
            if match:
                name=match.group(1).strip(' .-:')
                if name and name.lower() not in [a.lower() for a in found]:found.append(name)
    return found[:35]

@app.get('/api/documents')
def documents(subject_id:str='all',u=Depends(user_from_header)):
    with connection() as c:
        sid=sorted_subject(c,subject_id,u['id'])
        query='''SELECT d.id,d.subject_id,d.title,d.document_type,d.upload_kind,d.document_group_id,
          d.version,d.processing_status,d.created_at,d.provenance,
          (SELECT COUNT(*) FROM sections se WHERE se.document_id=d.id) section_count,
          (SELECT COUNT(*) FROM topic_suggestions se WHERE se.document_id=d.id AND se.selected=0) pending_topics,
          (SELECT l.task_id FROM assignment_document_tasks l WHERE l.owner_id=d.owner_id AND l.document_group_id=d.document_group_id) linked_task_id
          FROM documents d WHERE d.owner_id=?'''
        if sid:query+=' AND d.subject_id=?'
        query+=' AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.owner_id=d.owner_id AND newer.document_group_id=d.document_group_id AND newer.version>d.version) ORDER BY d.created_at DESC'
        return rows(c,query,(u['id'],sid) if sid else (u['id'],))

async def _save_uploaded_document(*,u,subject_id,document_type,file,original=None):
    """New documents are explicit; versions stay within a stable owner-scoped family."""
    if document_type not in {'syllabus','lecture','assignment','notes','other'}:raise HTTPException(422,'Unsupported document category')
    filename=Path(file.filename or '').name
    if not filename or filename in {'.','..'}:raise HTTPException(422,'Invalid file name')
    ext=Path(filename).suffix.lower()
    if ext not in {'.pdf','.pptx','.docx','.md','.txt'}:raise HTTPException(422,'Supported: PDF, PPTX, DOCX, Markdown and TXT')
    with connection() as c:
        owned(c,'subjects',subject_id,u['id'])
        if original is None:
            if row(c,'SELECT id FROM documents WHERE owner_id=? AND subject_id=? AND title=? COLLATE NOCASE',(u['id'],subject_id,filename)):
                raise HTTPException(409,'This document already exists. Select Upload New Version instead.')
            family=ID();version=1;title=filename
        else:
            base=owned(c,'documents',original,u['id'])
            if base['subject_id']!=subject_id:raise HTTPException(422,'Document subject mismatch')
            family=base['document_group_id'];title=base['title'];document_type=base['upload_kind']
            version=c.execute('SELECT COALESCE(MAX(version),0)+1 FROM documents WHERE owner_id=? AND document_group_id=?',(u['id'],family)).fetchone()[0]
    doc_id=ID();private=ROOT/'data'/'private'/u['id']/doc_id
    private.mkdir(parents=True,exist_ok=False)
    source=private/('source'+ext);size=0
    try:
        with source.open('wb') as f:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>350*1024*1024:raise HTTPException(413,'Maximum uploaded file size is 350 MB')
                f.write(chunk)
        if not size:raise HTTPException(422,'Empty document')
        chunks,rendered=extract_sections(source,ext)
        if not chunks:raise HTTPException(422,'No extractable text found. Scanned material needs searchable text')
        with connection() as c:
            c.execute('''INSERT INTO documents(id,owner_id,subject_id,title,document_type,version,stored_path,render_path,processing_status,created_at,provenance,document_group_id,upload_kind)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',(doc_id,u['id'],subject_id,title,ext.lstrip('.'),version,
                str(source.relative_to(ROOT)),str(rendered.relative_to(ROOT)) if rendered else None,
                'processed' if (ext!='.pptx' or rendered) else 'text_only_slides',NOW(),'student_upload',family,document_type))
            if original is not None:
                # A revised syllabus supersedes pending suggestions from earlier versions.
                # Keep the review history, but never present stale suggestions as current.
                c.execute('''UPDATE topic_suggestions SET selected=-1 WHERE owner_id=? AND selected=0
                    AND document_id IN (SELECT id FROM documents WHERE document_group_id=? AND id!=?)''',
                    (u['id'],family,doc_id))
            active_topics=rows(c,'SELECT id,name FROM topics WHERE owner_id=? AND subject_id=? AND archived_at IS NULL',(u['id'],subject_id))
            for num,heading,content in chunks:
                mapped=next((t['id'] for t in active_topics if t['name'].lower() in content.lower() or t['name'].lower() in heading.lower()),None)
                c.execute('INSERT INTO sections VALUES(?,?,?,?,?,?,?)',(ID(),u['id'],doc_id,mapped,num,heading,content))
            if document_type=='syllabus':
                for topic_name in suggestions_from_text(chunks):
                    if not any(t['name'].casefold()==topic_name.casefold() for t in active_topics):
                        c.execute('INSERT INTO topic_suggestions VALUES(?,?,?,?,0)',(ID(),u['id'],doc_id,topic_name))
            task_id=None
            if document_type=='assignment':
                linked=row(c,'SELECT task_id FROM assignment_document_tasks WHERE document_group_id=? AND owner_id=?',(family,u['id']))
                if linked:task_id=linked['task_id']
                else:
                    task_id=ID()
                    # 0 is a deliberate unconfigured sentinel, not an estimated duration.
                    # The planner excludes these tasks until the student sets time.
                    c.execute('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(task_id,u['id'],subject_id,None,Path(title).stem[:200],
                        'assignment',None,0,None,'not_started',2,None,NOW(),'uploaded_assignment'))
                    c.execute('INSERT INTO assignment_document_tasks VALUES(?,?,?,?,?)',(family,u['id'],subject_id,task_id,NOW()))
        return {'id':doc_id,'document_group_id':family,'title':title,'pages_or_sections':len(chunks),
            'version':version,'status':'processed' if rendered or ext!='.pptx' else 'text_only_slides',
            'upload_kind':document_type,'linked_task_id':task_id,'needs_details':document_type=='assignment' and task_id is not None and version==1,
            'note':'Text-only slide fallback when LibreOffice is unavailable.' if ext=='.pptx' and not rendered else None}
    except Exception:
        shutil.rmtree(private,ignore_errors=True)
        raise

@app.post('/api/documents/upload')
async def upload_document(subject_id:str=Form(...),document_type:str=Form('lecture'),file:UploadFile=File(...),u=Depends(user_from_header)):
    return await _save_uploaded_document(u=u,subject_id=subject_id,document_type=document_type,file=file)

@app.post('/api/documents/{doc_id}/versions')
async def upload_new_version(doc_id:str,file:UploadFile=File(...),u=Depends(user_from_header)):
    with connection() as c:base=owned(c,'documents',doc_id,u['id'])
    return await _save_uploaded_document(u=u,subject_id=base['subject_id'],document_type=base['upload_kind'],file=file,original=doc_id)

@app.get('/api/documents/{doc_id}/versions')
def document_versions(doc_id:str,u=Depends(user_from_header)):
    with connection() as c:
        doc=owned(c,'documents',doc_id,u['id'])
        return rows(c,'''SELECT id,document_group_id,title,version,document_type,upload_kind,
            processing_status,created_at FROM documents WHERE owner_id=? AND document_group_id=? ORDER BY version DESC''',(u['id'],doc['document_group_id']))

@app.delete('/api/documents/{doc_id}')
def permanently_delete_document(doc_id:str,u=Depends(user_from_header)):
    with connection() as c:
        d=owned(c,'documents',doc_id,u['id'])
        versions=rows(c,'SELECT id,stored_path,render_path FROM documents WHERE owner_id=? AND document_group_id=?',(u['id'],d['document_group_id']))
        # Historical quiz answers and question content are kept; section citations become null by FK.
        c.execute('DELETE FROM assignment_document_tasks WHERE owner_id=? AND document_group_id=?',(u['id'],d['document_group_id']))
        c.execute('DELETE FROM documents WHERE owner_id=? AND document_group_id=?',(u['id'],d['document_group_id']))
    # Only user-owned uploaded files can be erased. Shared synthetic source files are NEVER deleted.
    private_root=(ROOT/'data'/'private'/u['id']).resolve()
    for v in versions:
        folder=(private_root/v['id']).resolve()
        if folder.parent==private_root and folder.is_dir():shutil.rmtree(folder)
        for key in ('stored_path','render_path'):
            if not v[key]:continue
            actual=(ROOT/v[key]).resolve()
            if actual.is_file() and actual.is_relative_to(private_root):actual.unlink()
    return {'deleted':True,'deleted_versions':len(versions),'historical_quizzes_preserved':True,
            'source_links_unavailable':True,'linked_planner_task_preserved':True}

@app.get('/api/documents/{doc_id}/suggestions')
def get_suggestions(doc_id:str,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'documents',doc_id,u['id'])
        return rows(c,'SELECT id,title FROM topic_suggestions WHERE document_id=? AND owner_id=? AND selected=0',(doc_id,u['id']))

class ConfirmTopics(BaseModel):ids:list[str]
@app.post('/api/documents/{doc_id}/confirm-topics')
def confirm_topics(doc_id:str,info:ConfirmTopics,u=Depends(user_from_header)):
    created=[]
    with connection() as c:
        d=owned(c,'documents',doc_id,u['id'])
        for sid in info.ids[:35]:
            s=row(c,'SELECT * FROM topic_suggestions WHERE id=? AND document_id=? AND owner_id=?',(sid,doc_id,u['id']))
            if not s or s['selected']!=0:continue
            already=row(c,'SELECT id FROM topics WHERE subject_id=? AND LOWER(name)=LOWER(?)',(d['subject_id'],s['title']))
            if not already:
                tid=ID();n=c.execute('SELECT COUNT(*) FROM topics WHERE subject_id=?',(d['subject_id'],)).fetchone()[0]
                c.execute('INSERT INTO topics(id,owner_id,subject_id,name,description,sort_order) VALUES(?,?,?,?,?,?)',(tid,u['id'],d['subject_id'],s['title'],'',n+1));created.append(s['title'])
            c.execute('UPDATE topic_suggestions SET selected=1 WHERE id=?',(sid,))
    return {'created':created}

class TopicReview(BaseModel):
    action:str
    title:Optional[str]=Field(default=None,min_length=2,max_length=120)

@app.post('/api/topic-suggestions/{suggestion_id}/review')
def review_topic_suggestion(suggestion_id:str,info:TopicReview,u=Depends(user_from_header)):
    if info.action not in {'approve','reject'}:raise HTTPException(422,'Choose approve or reject')
    with connection() as c:
        suggestion=row(c,'''SELECT sg.*,d.subject_id FROM topic_suggestions sg JOIN documents d ON d.id=sg.document_id
            WHERE sg.id=? AND sg.owner_id=?''',(suggestion_id,u['id']))
        if not suggestion:raise HTTPException(404,'Suggestion not found')
        if suggestion['selected']!=0:raise HTTPException(409,'This suggestion was already reviewed')
        name=(info.title.strip() if info.title is not None else suggestion['title'].strip())
        if info.action=='approve' and len(name)<2:raise HTTPException(422,'Topic name is too short')
        created_id=None
        if info.action=='approve':
            dup=row(c,'SELECT id,archived_at FROM topics WHERE subject_id=? AND name=? COLLATE NOCASE',(suggestion['subject_id'],name))
            if dup and dup['archived_at']:raise HTTPException(409,'Previously removed topic name is reserved for history')
            if not dup:
                created_id=ID();seq=c.execute('SELECT COALESCE(MAX(sort_order),0)+1 FROM topics WHERE subject_id=?',(suggestion['subject_id'],)).fetchone()[0]
                c.execute('INSERT INTO topics(id,owner_id,subject_id,name,description,sort_order) VALUES(?,?,?,?,?,?)',
                    (created_id,u['id'],suggestion['subject_id'],name,'',seq))
        if info.action=='approve':
            tid=created_id or dup['id']
            for section in rows(c,'''SELECT se.id,se.content,se.title FROM sections se JOIN documents d ON d.id=se.document_id
                 WHERE se.owner_id=? AND d.subject_id=? AND se.topic_id IS NULL
                 AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version)''',(u['id'],suggestion['subject_id'])):
                if name.casefold() in (section['content']+' '+section['title']).casefold():
                    c.execute('UPDATE sections SET topic_id=? WHERE id=?',(tid,section['id']))
        c.execute('UPDATE topic_suggestions SET title=?,selected=? WHERE id=?',(name,1 if info.action=='approve' else -1,suggestion_id))
    return {'id':suggestion_id,'decision':info.action,'topic_id':created_id,'title':name,
            'already_exists':info.action=='approve' and created_id is None}

@app.get('/api/documents/{doc_id}/sections')
def document_sections(doc_id:str,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'documents',doc_id,u['id'])
        return rows(c,'SELECT id,section_no,title,substr(content,1,600) excerpt,topic_id FROM sections WHERE document_id=? ORDER BY section_no',(doc_id,))

@app.post('/api/documents/{doc_id}/secure-link')
def get_link(doc_id:str,section:int=1,u=Depends(user_from_header),authorization:Optional[str]=Header(default=None)):
    with connection() as c:
        d=owned(c,'documents',doc_id,u['id'])
        link=secrets.token_urlsafe(28)
        c.execute('INSERT INTO short_links VALUES(?,?,?,?,?)',(hashlib.sha256(link.encode()).hexdigest(),u['id'],doc_id,(datetime.now(timezone.utc)+timedelta(minutes=3)).isoformat(),hashlib.sha256(authorization.split(' ',1)[1].encode()).hexdigest()))
    return {'url':f'/api/documents/{doc_id}/view?access={link}&section={max(1,section)}','expires_in_seconds':180,'visual_pdf':bool(d['render_path'] or d['document_type']=='pdf')}

@app.get('/api/documents/{doc_id}/view')
def view_doc(doc_id:str,access:str,section:int=1):
    digest=hashlib.sha256(access.encode()).hexdigest()
    with connection() as c:
        valid=row(c,'SELECT d.* FROM short_links l JOIN documents d ON l.document_id=d.id AND l.owner_id=d.owner_id JOIN auth_tokens a ON a.token_hash=l.auth_token_hash AND a.user_id=l.owner_id WHERE l.token_hash=? AND l.document_id=? AND l.expires_at>? AND a.expires_at>?',(digest,doc_id,NOW(),NOW()))
        if not valid:raise HTTPException(403,'This private link expired. Open the source from StudyFlow again.')
        selected=row(c,'SELECT * FROM sections WHERE document_id=? AND section_no=?',(doc_id,section))
        sections=rows(c,'SELECT section_no,title FROM sections WHERE document_id=? ORDER BY section_no',(doc_id,))
    path=ROOT/(valid['render_path'] or valid['stored_path'])
    if not path.is_file():raise HTTPException(404,'Source file no longer available')
    if path.suffix.lower()=='.pdf':return FileResponse(path,media_type='application/pdf',headers={'Cache-Control':'no-store'})
    # Render extracted section only. Clearly distinguish from original slide visual.
    body=html.escape(selected['content'] if selected else 'Section not found')
    title=html.escape(valid['title'])
    kind='extracted slide text (original visual not available)' if valid['document_type']=='pptx' else 'extracted document section'
    links=' '.join(f'<a href="/api/documents/{doc_id}/view?access={html.escape(access)}&section={x["section_no"]}">{x["section_no"]}</a>' for x in sections[:120])
    return HTMLResponse(f'<html><head><meta charset="UTF-8"><title>{title}</title><style>body{{font:16px system-ui;background:#f6f7fb;color:#14213d;max-width:850px;margin:3rem auto}}main{{background:white;border:1px solid #333;border-radius:14px;padding:30px}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7}}a{{padding:4px 8px;color:#5941d8}}small{{color:#666}}</style></head><body><main><h2>{title}</h2><small>Version {valid["version"]} · {kind} · Section {section} · Time-limited private link</small><hr><pre>{body}</pre><hr>{links}</main></body></html>',headers={'Cache-Control':'no-store'})

# ---------- Smart Quiz, immutable attempts and review ----------
def serialize_question(c,q,show_solution=False):
    result={'id':q['id'],'subject_id':q['subject_id'],'topic_id':q['topic_id'],'kind':q['kind'],'question':q['question'],'options':json.loads(q['options_json']),'difficulty':q['difficulty'],'provenance':q['provenance']}
    if q['section_id']:
        src=row(c,'SELECT se.section_no,se.title,d.id document_id,d.title document_title,d.version FROM sections se JOIN documents d ON d.id=se.document_id WHERE se.id=?',(q['section_id'],))
        if src:result['source']=src
    if show_solution:result.update(correct=json.loads(q['correct_json']),explanation=q['explanation'])
    return result

def build_template_questions(c,subject,owner,kind):
    topics=rows(c,'SELECT t.* FROM topics t WHERE t.subject_id=? AND t.archived_at IS NULL',(subject,))
    for t in topics:
        if row(c,'''SELECT q.id FROM questions q LEFT JOIN sections se ON se.id=q.section_id
            LEFT JOIN documents d ON d.id=se.document_id WHERE q.owner_id=? AND q.topic_id=? AND q.kind=?
            AND (q.section_id IS NULL OR NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version)) LIMIT 1''',(owner,t['id'],kind)):continue
        evidence=row(c,'SELECT se.* FROM sections se JOIN documents d ON d.id=se.document_id WHERE se.topic_id=? AND d.owner_id=? AND d.processing_status IN ("processed","text_only_slides") AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version) LIMIT 1',(t['id'],owner))
        definition=(t['description'] or '').strip()
        if not definition and evidence:
            sentences=[x.strip() for x in re.split(r'[\n.]',evidence['content']) if len(x.strip())>35]
            definition=sentences[0][:260] if sentences else ''
        if not definition:continue
        other=[z['description'][:260] for z in topics if z['id']!=t['id'] and len(z['description'].strip())>24][:3]
        if kind=='single_choice':
            if len(other)<3:continue
            options=[definition]+other
            # Deterministically rotate position so answer is not always A.
            shift=sum(ord(ch) for ch in t['name'])%4
            options=options[shift:]+options[:shift]
            answer='ABCD'[options.index(definition)]
            question=f'Which description best matches {t["name"]}?'
        elif kind=='true_false':
            options=['True','False'];answer='True';question=f'True or False: {t["name"]}: {definition}'
        elif kind=='multiple_select':
            # Do not invent a second correct statement from a single fact.
            continue
        elif kind in ('short_answer','coding'):
            options=[];answer={'rubric':definition}
            question=(f'Explain {t["name"]} in your own words, using an example.' if kind=='short_answer' else f'Write pseudocode or explain the algorithmic steps for {t["name"]}. Execution is not performed.')
        else:continue
        c.execute('INSERT INTO questions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(ID(),owner,subject,t['id'],kind,question,json.dumps(options),json.dumps(answer),definition,'introductory',evidence['id'] if evidence else None,'template_from_material'))

@app.post('/api/quiz/start')
def start_quiz(info:QuizStart,u=Depends(user_from_header)):
    if info.mode not in {'practice','mock_exam'}:raise HTTPException(422,'Choose practice or mock_exam')
    if info.format not in {'single_choice','true_false','multiple_select','short_answer','coding'}:raise HTTPException(422,'Unsupported question format')
    with connection() as c:
        owned(c,'subjects',info.subject_id,u['id'])
        build_template_questions(c,info.subject_id,u['id'],info.format)
        selected=info.topic_ids
        if selected:
            for t in selected:
                tt=owned(c,'topics',t,u['id'])
                if tt['subject_id']!=info.subject_id or tt['archived_at']:raise HTTPException(422,'Topic is not active in this subject')
        qlist=rows(c,'''SELECT q.* FROM questions q LEFT JOIN topics tp ON tp.id=q.topic_id
        LEFT JOIN sections se ON se.id=q.section_id LEFT JOIN documents d ON d.id=se.document_id
        WHERE q.owner_id=? AND q.subject_id=? AND q.kind=? AND (tp.id IS NULL OR tp.archived_at IS NULL)
        AND (q.section_id IS NULL OR NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version)) ORDER BY q.id''',(u['id'],info.subject_id,info.format))
        if selected:qlist=[x for x in qlist if x['topic_id'] in selected]
        if not qlist:raise HTTPException(422,'No source-supported questions yet for this selection. Add topics and learning materials first, or select single-choice questions in the demo.')
        if len(qlist)<info.count:
            raise HTTPException(422,
                f'You requested {info.count} questions, but only {len(qlist)} distinct source-supported '
                f'{info.format.replace("_", " ")} questions are available for this selection. '
                'Select more topics, choose a smaller question count, or add more learning material. '
                'No incomplete quiz was started.')
        # Deterministic but varied per attempt; no secret data in start response.
        import random
        rand=random.Random(secrets.randbits(64));rand.shuffle(qlist);chosen=qlist[:info.count]
        aid=ID();c.execute('INSERT INTO quiz_attempts VALUES(?,?,?,?,?,?,?,?,?,?,?)',(aid,u['id'],info.subject_id,info.mode,'in_progress',NOW(),None,json.dumps([x['id'] for x in chosen]),None,None,None))
        result=[serialize_question(c,x,False) for x in chosen]
        if info.mode=='mock_exam':
            for item in result:item.pop('source',None)
    return {'attempt_id':aid,'mode':info.mode,'status':'in_progress','questions':result,'requested_count':info.count,'actual_count':len(result),'note':'Only source-supported questions are included. Short-answer and coding concept answers require review.'}

class CheckAnswer(BaseModel):question_id:str;selected:object
@app.post('/api/quiz/attempts/{attempt_id}/check')
def check_practice_answer(attempt_id:str,info:CheckAnswer,u=Depends(user_from_header)):
    with connection() as c:
        a=owned(c,'quiz_attempts',attempt_id,u['id'])
        if a['mode']!='practice' or a['status']!='in_progress':raise HTTPException(403,'Feedback is unavailable during a mock exam')
        if info.question_id not in json.loads(a['question_ids']):raise HTTPException(404,'Question not in attempt')
        q=owned(c,'questions',info.question_id,u['id'])
        correct=json.loads(q['correct_json'])
        if q['kind'] in ('short_answer','coding'):
            return {'needs_review':True,'feedback':'This response requires rubric-based review after submission.'}
        passed=sorted(info.selected)==sorted(correct) if isinstance(info.selected,list) and isinstance(correct,list) else str(info.selected)==str(correct)
        return {'correct':passed,'expected':correct,'explanation':q['explanation']}

@app.get('/api/quiz/attempts')
def attempts(subject_id:str='all',u=Depends(user_from_header)):
    with connection() as c:
        s=sorted_subject(c,subject_id,u['id'])
        return rows(c,'''SELECT a.id,a.subject_id,a.mode,a.status,a.started_at,a.submitted_at,a.score,a.points,a.possible,
            (SELECT COUNT(*) FROM quiz_answers z WHERE z.attempt_id=a.id) answer_count FROM quiz_attempts a WHERE a.owner_id=?'''+(' AND a.subject_id=?' if s else '')+' ORDER BY a.started_at DESC LIMIT 150',(u['id'],s) if s else (u['id'],))

@app.get('/api/quiz/attempts/{attempt_id}')
def attempt_details(attempt_id:str,u=Depends(user_from_header)):
    with connection() as c:
        att=owned(c,'quiz_attempts',attempt_id,u['id']);submitted=att['status']!='in_progress'
        ids=json.loads(att['question_ids'])
        if not ids:ids=[x['question_id'] for x in rows(c,'SELECT question_id FROM quiz_answers WHERE attempt_id=?',(attempt_id,))]
        detail=[]
        for qid in ids:
            q=row(c,'SELECT * FROM questions WHERE id=? AND owner_id=?',(qid,u['id']))
            if not q:continue
            obj=serialize_question(c,q,submitted)
            if not submitted and att['mode']=='mock_exam':obj.pop('source',None)
            answer=row(c,'SELECT answer_json,correct,points,review_status,feedback FROM quiz_answers WHERE attempt_id=? AND question_id=?',(attempt_id,qid))
            if answer:
                obj['selected']=json.loads(answer.pop('answer_json'));obj.update(answer)
            detail.append(obj)
        return {'attempt':att,'questions':detail}

@app.put('/api/quiz/attempts/{attempt_id}/draft')
def save_quiz_draft(attempt_id:str,info:QuizDraft,u=Depends(user_from_header)):
    with connection() as c:
        attempt=owned(c,'quiz_attempts',attempt_id,u['id'])
        if attempt['status']!='in_progress':raise HTTPException(409,'Cannot save answers after submitting')
        ids=set(json.loads(attempt['question_ids']))
        if any(qid not in ids for qid in info.answers):raise HTTPException(422,'Question does not belong to this quiz')
        if any(len(json.dumps(v))>15000 for v in info.answers.values()):raise HTTPException(422,'Answer too long')
        c.execute('INSERT INTO quiz_drafts(attempt_id,owner_id,answers_json,updated_at) VALUES(?,?,?,?) ON CONFLICT(attempt_id) DO UPDATE SET answers_json=excluded.answers_json,updated_at=excluded.updated_at',
                  (attempt_id,u['id'],json.dumps(info.answers),NOW()))
    return {'saved':True,'answers_count':len(info.answers)}

@app.get('/api/quiz/attempts/{attempt_id}/resume')
def resume_quiz(attempt_id:str,u=Depends(user_from_header)):
    with connection() as c:
        att=owned(c,'quiz_attempts',attempt_id,u['id'])
        if att['status']!='in_progress':raise HTTPException(409,'This quiz is already finished')
        ids=json.loads(att['question_ids'])
        bank=[]
        for qid in ids:
            q=owned(c,'questions',qid,u['id'])
            question=serialize_question(c,q,False)
            if att['mode']=='mock_exam':question.pop('source',None)
            bank.append(question)
        draft=row(c,'SELECT answers_json FROM quiz_drafts WHERE attempt_id=? AND owner_id=?',(attempt_id,u['id']))
        return {'attempt_id':attempt_id,'mode':att['mode'],'status':'in_progress',
                'questions':bank,'requested_count':len(bank),'actual_count':len(bank),
                'saved_answers':json.loads(draft['answers_json']) if draft else {},
                'note':'This quiz was resumed without revealing mock-exam answers.'}

@app.post('/api/quiz/attempts/{attempt_id}/submit')
def submit_quiz(attempt_id:str,info:QuizSubmit,u=Depends(user_from_header)):
    with connection() as c:
        att=owned(c,'quiz_attempts',attempt_id,u['id'])
        if att['status']!='in_progress':raise HTTPException(409,'This attempt has already been submitted')
        ids=json.loads(att['question_ids']);points=0;graded=0;needs_review=False
        draft=row(c,'SELECT answers_json FROM quiz_drafts WHERE attempt_id=? AND owner_id=?',(att['id'],u['id']))
        answers={**(json.loads(draft['answers_json']) if draft else {}),**info.answers}
        if any(qid not in ids for qid in answers):raise HTTPException(422,'Unknown question in submission')
        for qid in ids:
            q=owned(c,'questions',qid,u['id'])
            actual=answers.get(qid,'')
            correct=json.loads(q['correct_json'])
            if q['kind'] in ('short_answer','coding'):
                passed=None;earned=0;review='needs_review';feedback='Awaiting rubric-based review. Automatic grading is not claimed.';needs_review=True
            else:
                if q['kind']=='multiple_select':passed=sorted(actual or [])==sorted(correct or []) if isinstance(actual,list) and isinstance(correct,list) else False
                else:passed=str(actual)==str(correct)
                earned=1 if passed else 0;review='graded';feedback=q['explanation'] if not passed else 'Correct answer'
                points+=earned;graded+=1
            c.execute('INSERT INTO quiz_answers VALUES(?,?,?,?,?,?,?,?,?)',(ID(),u['id'],att['id'],qid,json.dumps(actual),None if passed is None else int(passed),earned,review,feedback))
        possible=len(ids)
        # Whole-quiz score is unknown until subjective grading completed.
        score=round(100*points/possible,1) if possible and not needs_review else None
        status='review_needed' if needs_review else 'submitted'
        c.execute('UPDATE quiz_attempts SET status=?,submitted_at=?,score=?,points=?,possible=? WHERE id=?',(status,NOW(),score,points,possible,att['id']))
        c.execute('DELETE FROM quiz_drafts WHERE attempt_id=?',(att['id'],))
    return {'status':status,'score':score,'points':points,'possible':possible,'needs_review':needs_review}

# ---------- Planner, study time, prediction and revision ----------
@app.get('/api/planner/tasks')
def planner_tasks(subject_id:str='all',u=Depends(user_from_header)):
    with connection() as c:
        s=sorted_subject(c,subject_id,u['id'])
        tasks=rows(c,'''SELECT t.*,s.name subject_name,tp.name topic_name,
        COALESCE((SELECT SUM(e.minutes) FROM time_entries e WHERE e.task_id=t.id),0) actual_minutes,
        (SELECT doc.id FROM assignment_document_tasks l JOIN documents doc ON doc.document_group_id=l.document_group_id AND doc.owner_id=l.owner_id WHERE l.task_id=t.id ORDER BY doc.version DESC LIMIT 1) linked_document_id
        FROM tasks t JOIN subjects s ON s.id=t.subject_id LEFT JOIN topics tp ON tp.id=t.topic_id
        WHERE t.owner_id=?'''+(' AND t.subject_id=?' if s else '')+' ORDER BY CASE WHEN t.status="completed" THEN 1 ELSE 0 END,t.due_date ASC,t.priority DESC LIMIT 250',(u['id'],s) if s else (u['id'],))
        hist=rows(c,'''SELECT t.task_type,t.planned_minutes,SUM(e.minutes) actual FROM tasks t JOIN time_entries e ON e.task_id=t.id
        WHERE t.owner_id=? AND t.status='completed' GROUP BY t.id''',(u['id'],))
    for t in tasks:
        t['needs_details']=t['task_type']=='assignment' and t['planned_minutes']==0
        comparable=[x['actual'] for x in hist if x['task_type']==t['task_type'] and x['actual']>0]
        count=len(comparable)
        if t['needs_details']:
            t['suggested_minutes']=None;t['estimate_reason']='Student must enter estimated study time.'
        elif count>=3:
            t['suggested_minutes']=round(statistics.median(comparable));t['estimate_reason']=f'Median of {count} completed comparable tasks (fictional history included for demo).'
            if count>=5:
                lo=sorted(comparable)[max(0,int(count*.2)-1)];hi=sorted(comparable)[min(count-1,int(count*.8))]
                t['estimate_range']=[lo,hi]
        else:
            t['suggested_minutes']=t['estimated_minutes'] or t['planned_minutes']
            t['estimate_reason']=f'Provisional estimate. Only {count} comparable completed tasks recorded.'
    return tasks

@app.post('/api/planner/tasks')
def add_task(info:TaskIn,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',info.subject_id,u['id'])
        if info.topic_id:
            t=owned(c,'topics',info.topic_id,u['id'])
            if t['subject_id']!=info.subject_id:raise HTTPException(422,'Topic mismatch')
        tid=ID();c.execute('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(tid,u['id'],info.subject_id,info.topic_id,info.title,info.task_type,info.due_date,info.planned_minutes,None,'not_started',info.priority,None,NOW(),'student_entered'))
    return {'id':tid}

class TaskPatch(BaseModel):status:Optional[str]=None;planned_minutes:Optional[int]=Field(default=None,ge=1,le=1440);due_date:Optional[str]=None;priority:Optional[int]=Field(default=None,ge=1,le=4)
@app.patch('/api/planner/tasks/{task_id}')
def patch_task(task_id:str,info:TaskPatch,u=Depends(user_from_header)):
    changes=info.model_dump(exclude_unset=True)
    if 'status' in changes and changes['status'] not in {'not_started','in_progress','paused','completed'}:raise HTTPException(422,'Invalid task status')
    with connection() as c:
        t=owned(c,'tasks',task_id,u['id'])
        for key,v in changes.items():
            if key not in ('status','planned_minutes','due_date','priority'):continue
            c.execute(f'UPDATE tasks SET {key}=? WHERE id=?',(v,task_id))
            if str(t[key])!=str(v):c.execute('INSERT INTO audit_log VALUES(?,?,?,?,?,?,?,?)',(ID(),u['id'],'task',task_id,key,str(t[key]),str(v),NOW()))
        if changes.get('status')=='completed':c.execute('UPDATE tasks SET completed_at=? WHERE id=?',(NOW(),task_id))
        if 'status' in changes and changes['status']!='completed':c.execute('UPDATE tasks SET completed_at=NULL WHERE id=?',(task_id,))
    return {'ok':True}

@app.get('/api/planner/tasks/{task_id}')
def task_detail(task_id:str,u=Depends(user_from_header)):
    with connection() as c:
        t=owned(c,'tasks',task_id,u['id'])
        actual=row(c,'SELECT COALESCE(SUM(minutes),0) total FROM time_entries WHERE owner_id=? AND task_id=?',(u['id'],task_id))
        return {**t,'actual_minutes':actual['total'],
            'needs_details':t['task_type']=='assignment' and t['planned_minutes']==0}

@app.get('/api/planner/tasks/{task_id}/entries')
def get_entries(task_id:str,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'tasks',task_id,u['id'])
        return rows(c,'SELECT * FROM time_entries WHERE task_id=? ORDER BY occurred_at DESC',(task_id,))

def _validated_time(info,user):
    from zoneinfo import ZoneInfo
    if info.entry_type not in {'timer','manual'}:raise HTTPException(422,'Entry must be timer or manual')
    if info.entry_type=='timer':
        if bool(info.started_at) != bool(info.ended_at):raise HTTPException(422,'Timer requires start and end timestamps together')
        if info.started_at and info.ended_at:
            if not info.started_at.tzinfo or not info.ended_at.tzinfo:raise HTTPException(422,'Timer timestamps require UTC offsets')
            elapsed=(info.ended_at-info.started_at).total_seconds()/60
            if elapsed<=0 or abs(elapsed-info.minutes)>1:raise HTTPException(422,'Timer duration does not match actual interval')
            return (info.started_at.astimezone(timezone.utc).isoformat(),info.ended_at.astimezone(timezone.utc).isoformat(),None)
        # Legacy UI timer posts minutes only. Treat as unverified duration, do not invent start/end.
        return (None,None,datetime.now(ZoneInfo(user['timezone'])).date().isoformat())
    if info.started_at or info.ended_at:raise HTTPException(422,'Manual records cannot have timer intervals')
    return (None,None,(info.occurred_on or datetime.now(ZoneInfo(user['timezone'])).date()).isoformat())

@app.post('/api/planner/tasks/{task_id}/entries')
def add_entry(task_id:str,info:TimeIn,u=Depends(user_from_header),idempotency_key:Optional[str]=Header(default=None)):
    start,end,day=_validated_time(info,u)
    payload=info.model_dump(mode='json'); payload['task_id']=task_id
    fingerprint=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    with connection() as c:
        owned(c,'tasks',task_id,u['id'])
        if idempotency_key:
            if len(idempotency_key)>128:raise HTTPException(422,'Idempotency key too long')
            prior=row(c,'SELECT * FROM request_idempotency WHERE owner_id=? AND operation=? AND idempotency_key=?',(u['id'],'log_time',idempotency_key))
            if prior:
                if prior['payload_hash']!=fingerprint:raise HTTPException(409,'Idempotency key was reused with different data')
                return json.loads(prior['response_json'])
        eid=ID();c.execute('''INSERT INTO time_entries (id,owner_id,task_id,entry_type,minutes,occurred_at,updated_at,started_at,ended_at,occurred_on)
                              VALUES(?,?,?,?,?,?,?,?,?,?)''',(eid,u['id'],task_id,info.entry_type,info.minutes,NOW(),None,start,end,day))
        result={'id':eid,'task_id':task_id,'minutes':info.minutes,'entry_type':info.entry_type,'occurred_on':day}
        if idempotency_key:c.execute('INSERT INTO request_idempotency VALUES(?,?,?,?,?)',(u['id'],'log_time',idempotency_key,fingerprint,json.dumps(result)))
        return result

@app.get('/api/planner/entries/{entry_id}')
def time_entry_detail(entry_id:str,u=Depends(user_from_header)):
    with connection() as c:
        e=owned(c,'time_entries',entry_id,u['id'])
        task=owned(c,'tasks',e['task_id'],u['id'])
        return {**e,'subject_id':task['subject_id'],'task_title':task['title']}

@app.patch('/api/planner/entries/{entry_id}')
def edit_entry(entry_id:str,info:TimeIn,u=Depends(user_from_header)):
    start,end,day=_validated_time(info,u)
    with connection() as c:
        ent=owned(c,'time_entries',entry_id,u['id'])
        if ent.get('source_revision_id'):raise HTTPException(409,'Edit the linked revision session rather than its generated time entry')
        if info.occurred_on is None:day=ent.get('occurred_on') # preserve legacy timestamp rather than rewriting its date
        if info.started_at is None and info.ended_at is None:
            start=ent.get('started_at');end=ent.get('ended_at')
        if ent['minutes']!=info.minutes or (day!=ent.get('occurred_on')):
            c.execute('UPDATE time_entries SET minutes=?,updated_at=?,started_at=?,ended_at=?,occurred_on=? WHERE id=?',(info.minutes,NOW(),start,end,day,entry_id))
            c.execute('INSERT INTO audit_log VALUES(?,?,?,?,?,?,?,?)',(ID(),u['id'],'time_entry',entry_id,'duration/date',str(ent['minutes']),str(info.minutes),NOW()))
    return {'ok':True}

@app.get('/api/planner/availability')
def availability(u=Depends(user_from_header)):
    with connection() as c:return rows(c,'SELECT weekday,available_minutes FROM availability WHERE owner_id=? ORDER BY weekday',(u['id'],))

@app.put('/api/planner/availability')
def set_availability(info:AvailabilityIn,u=Depends(user_from_header)):
    with connection() as c:
        for k,m in info.days.items():
            try:day=int(k)
            except ValueError:raise HTTPException(422,'Invalid weekday')
            if day not in range(7) or not 0<=m<=1440:raise HTTPException(422,'Minutes must be 0-1440 and weekday 0-6')
            c.execute('INSERT OR REPLACE INTO availability VALUES(?,?,?)',(u['id'],day,m))
    return {'ok':True}

@app.get('/api/planner/analytics')
def planner_analytics(subject_id:str='all',u=Depends(user_from_header)):
    with connection() as c:
        s=sorted_subject(c,subject_id,u['id'])
        args=(u['id'],s) if s else (u['id'],)
        tasks=rows(c,'''SELECT t.id,t.planned_minutes,t.status,t.task_type,COALESCE(SUM(e.minutes),0) actual_minutes
        FROM tasks t LEFT JOIN time_entries e ON e.task_id=t.id WHERE t.owner_id=?'''+(' AND t.subject_id=?' if s else '')+' GROUP BY t.id',args)
        daily=rows(c,'''SELECT substr(e.occurred_at,1,10) day,SUM(e.minutes) minutes FROM time_entries e JOIN tasks t ON e.task_id=t.id
        WHERE e.owner_id=?'''+(' AND t.subject_id=?' if s else '')+' GROUP BY substr(e.occurred_at,1,10) ORDER BY day DESC LIMIT 30',args)
    planned=sum(t['planned_minutes'] for t in tasks)
    actual=sum(t['actual_minutes'] for t in tasks)
    completed=[t for t in tasks if t['status']=='completed']
    return {'planned_minutes':planned,'actual_minutes':actual,'completed_planned_minutes':sum(t['planned_minutes'] for t in completed),
            'completed_actual_minutes':sum(t['actual_minutes'] for t in completed),'daily':daily[::-1],
            'task_count':len(tasks),'completed_count':len(completed),'notes':'Historical synthetic dates remain unchanged; totals are computed from saved individual time entries.'}

# ---------- Explainable recommendations and saved feedback ----------
@app.get('/api/recommendations')
def recommendations(subject_id:str='all',goal:str='',limit:int=6,u=Depends(user_from_header)):
    """Personalized content ranker, plus validated same-catalog SVD when available."""
    with connection() as c:
        sid=sorted_subject(c,subject_id,u['id'])
        return recommend_for(c,u,sid,goal,limit)

@app.get('/api/intelligence/summary')
def academic_intelligence_summary(subject_id:str='all',u=Depends(user_from_header)):
    """One owner-scoped learning -> diagnosis -> recommendation -> plan story."""
    with connection() as c:
        sid=sorted_subject(c,subject_id,u['id'])
        return intelligence_summary(c,u,sid)

class ExposureBatch(BaseModel):
    resource_ids:list[str]=Field(min_length=1,max_length=20)
    surface:str=Field(default='dashboard',max_length=40)
    request_id:str=Field(min_length=8,max_length=100)

@app.post('/api/recommendations/exposures')
def save_recommendation_exposures(info:ExposureBatch,u=Depends(user_from_header)):
    """Logs which recommendations were actually displayed; idempotent per view."""
    if info.surface not in {'dashboard','learning_journey','study_planner','my_subjects'}:
        raise HTTPException(422,'Unsupported recommendation surface')
    if len(info.resource_ids)!=len(set(info.resource_ids)):
        raise HTTPException(422,'Duplicate resource IDs')
    with connection() as c:
        n=0
        for rid in info.resource_ids:
            if not row(c,'SELECT id FROM resources WHERE id=?',(rid,)):
                raise HTTPException(404,'Resource not found')
            # Verify this is a PUBLIC catalog resource for an owned subject.
            if not row(c,'SELECT 1 AS permitted FROM resources r JOIN subjects s ON s.code=r.code AND s.owner_id=? WHERE r.id=?',(u['id'],rid)):
                raise HTTPException(403,'Resource not in your subject catalog')
            cur=c.execute('INSERT OR IGNORE INTO recommendation_exposures (id,owner_id,resource_id,surface,request_id,shown_at) VALUES(?,?,?,?,?,?)',(ID(),u['id'],rid,info.surface,info.request_id,NOW()))
            n+=cur.rowcount
    return {'saved':n,'total':len(info.resource_ids)}

class FeedbackIn(BaseModel):action:str
@app.post('/api/recommendations/{resource_id}/feedback')
def recommendation_feedback(resource_id:str,info:FeedbackIn,u=Depends(user_from_header)):
    if info.action not in {'view','bookmark','helpful','not_helpful'}:raise HTTPException(422,'Unsupported feedback')
    with connection() as c:
        if not row(c,'SELECT id FROM resources WHERE id=?',(resource_id,)):raise HTTPException(404,'Resource not found')
        c.execute('INSERT INTO interactions VALUES(?,?,?,?,?)',(ID(),u['id'],resource_id,info.action,NOW()))
    return {'ok':True}

@app.get('/api/resources/{resource_id}/content')
def resource_content(resource_id:str,u=Depends(user_from_header)):
    with connection() as c:
        r=row(c,'SELECT * FROM resources WHERE id=?',(resource_id,))
        if not r:raise HTTPException(404,'Resource not found')
        if not row(c,'SELECT 1 x FROM subjects WHERE owner_id=? AND code=?',(u['id'],r['code'])):raise HTTPException(403,'Enroll in this subject first')
    path=(ROOT/'synthetic'/r['relative_path']).resolve()
    if not path.is_relative_to((ROOT/'synthetic'/'resources').resolve()) or not path.is_file():raise HTTPException(404,'Resource file not found')
    return {'title':r['title'],'text':path.read_text(encoding='utf-8'),'provenance':r['provenance']}

# ---------- Grounded document retrieval and chat history ----------
def search_sources(c,owner,subject,question,source_ids=None,limit=4):
    """Owner-scoped hybrid FTS5 BM25 plus local TF-IDF cosine retrieval."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    tokens=[t for t in re.findall(r'[A-Za-z0-9]{3,}',question.lower()) if t not in {'what','does','with','from','about','this','that','please','could','explain','help','study','revise','minutes','tell'}]
    if not tokens:return []
    docs=rows(c,'SELECT se.id,se.document_id,se.section_no,se.title,se.content,d.title document_title,d.version,d.subject_id FROM sections se JOIN documents d ON d.id=se.document_id WHERE se.owner_id=? AND d.subject_id=? AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version) LIMIT 1000',(owner,subject))
    if source_ids:docs=[x for x in docs if x['document_id'] in source_ids]
    if not docs:return []
    fts={}
    try:
        query=' OR '.join('"'+t+'"' for t in tokens[:15])
        matches=rows(c,'''SELECT f.section_id,bm25(sections_fts) fts_score FROM sections_fts f
             JOIN sections se ON se.id=f.section_id JOIN documents d ON d.id=se.document_id
             WHERE sections_fts MATCH ? AND f.owner_id=? AND d.subject_id=? ORDER BY fts_score LIMIT 200''',(query,owner,subject))
        fts={x['section_id']:1/(1+rank) for rank,x in enumerate(matches)}
    except Exception:
        pass
    try:
        tf=TfidfVectorizer(stop_words='english',max_features=20000,ngram_range=(1,2)).fit_transform([x['title']+' '+x['content'][:4000] for x in docs]+[question])
        similarities=cosine_similarity(tf[:-1],tf[-1:]).ravel()
        scores=[.55*float(similarities[i])+.45*fts.get(d['id'],0) for i,d in enumerate(docs)]
    except ValueError:
        scores=[.45*fts.get(d['id'],0) for d in docs]
    ranks=sorted(zip(scores,docs),key=lambda x:-x[0])
    return [d for score,d in ranks if score>.01][:limit]

@app.get('/api/tutor/history')
def tutor_history(subject_id:str,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',subject_id,u['id'])
        return rows(c,'SELECT * FROM chats WHERE owner_id=? AND subject_id=? ORDER BY created_at DESC LIMIT 80',(u['id'],subject_id))[::-1]

@app.get('/api/tutor/notes')
def tutor_notes(subject_id:str,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',subject_id,u['id'])
        return rows(c,'SELECT * FROM notes WHERE owner_id=? AND subject_id=? ORDER BY created_at DESC',(u['id'],subject_id))

@app.post('/api/tutor/notes')
def save_note(info:ChatNote,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',info.subject_id,u['id'])
        nid=ID();c.execute('INSERT INTO notes VALUES(?,?,?,?,?,?)',(nid,u['id'],info.subject_id,info.title[:120],info.content[:12000],NOW()))
    return {'id':nid}

@app.post('/api/tutor/ask')
def ask_tutor(info:TutorIn,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',info.subject_id,u['id'])
        if info.source_ids:
            for doc in info.source_ids:
                d=owned(c,'documents',doc,u['id'])
                if d['subject_id']!=info.subject_id:raise HTTPException(403,'Source does not belong to selected subject')
        matched=search_sources(c,u['id'],info.subject_id,info.message,info.source_ids)
        citations=[{'document_id':x['document_id'],'document_title':x['document_title'],'version':x['version'],'section':x['section_no'],'label':x['title'],'excerpt':x['content'][:310]} for x in matched]
        if matched:
            excerpts=[f'{i+1}. {x["document_title"]}, {x["title"]}: {x["content"][:550].strip()}' for i,x in enumerate(matched)]
            answer='Here are the most relevant passages from your uploaded study material:\n\n'+'\n\n'.join(excerpts)+'\n\nReview the linked source sections for full context. This is an extractive study aid, not a verified generated explanation.'
            mode='retrieval'
        else:
            answer='I could not find enough evidence in the selected uploaded materials. Try a different question, select more sources, or upload the relevant lecture. I will not invent a citation.'
            mode='no_source'
        if info.use_ollama and matched:
            prompt='You are a cautious study tutor. Answer only from the following evidence. If insufficient, say so. Use clear simple language. Cite source numbers.\nEVIDENCE:\n'+'\n'.join(excerpts)+'\nSTUDENT QUESTION: '+info.message
            payload=json.dumps({'model':os.getenv('OLLAMA_MODEL','qwen3:1.7b'),'prompt':prompt,'stream':False,'options':{'num_predict':320}}).encode()
            try:
                req=urllib.request.Request('http://127.0.0.1:11434/api/generate',data=payload,headers={'Content-Type':'application/json'},method='POST')
                with urllib.request.urlopen(req,timeout=18) as res:
                    generated=json.loads(res.read(250000).decode()).get('response','').strip()
                if generated:answer=generated;mode='local_ollama_unverified_explanation'
            except Exception:
                answer+='\n\nLocal Ollama was unavailable, so I used the evidence-only fallback.'
                mode='retrieval_fallback'
        c.execute('INSERT INTO chats VALUES(?,?,?,?,?,?,?)',(ID(),u['id'],info.subject_id,'user',info.message,'[]',NOW()))
        c.execute('INSERT INTO chats VALUES(?,?,?,?,?,?,?)',(ID(),u['id'],info.subject_id,'assistant',answer,json.dumps(citations),NOW()))
    return {'answer':answer,'citations':citations,'mode':mode,'disclaimer':'Model-generated text may be inaccurate; always verify linked evidence.' if 'ollama' in mode else None}

# ---------- Learning Journey (one consistent database) ----------
@app.get('/api/journey')
def journey(subject_id:str,u=Depends(user_from_header)):
    with connection() as c:
        subject=owned(c,'subjects',subject_id,u['id'])
        top=rows(c,'''SELECT t.id,t.name,t.sort_order,COUNT(DISTINCT s.document_id) material_count,
              (SELECT COUNT(*) FROM quiz_answers a JOIN questions q ON q.id=a.question_id WHERE q.topic_id=t.id AND a.owner_id=?) attempts,
              (SELECT ROUND(100.0*AVG(a.correct),1) FROM quiz_answers a JOIN questions q ON q.id=a.question_id WHERE q.topic_id=t.id AND a.owner_id=? AND a.correct IS NOT NULL) correct_rate
              FROM topics t LEFT JOIN sections s ON s.topic_id=t.id WHERE t.subject_id=? AND t.archived_at IS NULL GROUP BY t.id ORDER BY t.sort_order''',(u['id'],u['id'],subject_id))
        attempts=rows(c,'SELECT id,score,submitted_at,mode,status FROM quiz_attempts WHERE owner_id=? AND subject_id=? AND status!="in_progress" ORDER BY submitted_at',(u['id'],subject_id))
        mistakes=rows(c,'''SELECT q.question,q.explanation,q.id question_id,COUNT(*) incorrect FROM quiz_answers a
             JOIN questions q ON q.id=a.question_id WHERE a.owner_id=? AND q.subject_id=? AND a.correct=0 GROUP BY q.id ORDER BY incorrect DESC LIMIT 15''',(u['id'],subject_id))
        tasks=rows(c,'SELECT status FROM tasks WHERE owner_id=? AND subject_id=?',(u['id'],subject_id))
    for x in top:
        x['mastery_label']='Not Assessed' if not x['attempts'] else ('Mastered' if x['attempts']>=6 and (x['correct_rate'] or 0)>=80 and topic_mastered_count(u['id'],x['id'])>=2 else 'In Progress')
    n=len(top)
    mastered=sum(x['mastery_label']=='Mastered' for x in top);prog=sum(x['mastery_label']=='In Progress' for x in top)
    covered=sum(x['material_count']>0 for x in top)
    return {'subject':subject,'topics':top,'quiz_trend':attempts[-30:],'mistakes':mistakes,
            'metrics':{'overall_progress':round(100*sum(bool(x['material_count'] or x['attempts']) for x in top)/n) if n else None,
             'syllabus_coverage':round(100*covered/n) if n else None,'topics':n,'mastered':mastered,'in_progress':prog,'not_started':n-mastered-prog,
             'assignments':len(rows_for_assignments(subject_id,u['id']))}}

def rows_for_assignments(subject,owner):
    with connection() as c:return rows(c,"SELECT id FROM tasks WHERE owner_id=? AND subject_id=? AND task_type='assignment'",(owner,subject))

# ---------- Settings, opt-in email preview, privacy ----------
@app.get('/api/settings')
def settings(u=Depends(user_from_header)):
    with connection() as c:
        st=row(c,'SELECT * FROM settings WHERE owner_id=?',(u['id'],))
    return {**st,'name':u['name'],'email':u['email'],'timezone':u['timezone'],'is_demo':bool(u['is_demo'])}

@app.put('/api/settings')
def update_settings(info:SettingsIn,u=Depends(user_from_header)):
    if info.frequency not in {'daily','weekly','important'}:raise HTTPException(422,'Invalid reminder frequency')
    for key in ['send_time','quiet_start','quiet_end']:
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',getattr(info,key)):raise HTTPException(422,'Time must use HH:MM')
    if not 10<=info.daily_goal<=720 or not 5<=info.revision_minutes<=180:raise HTTPException(422,'Invalid study preference duration')
    with connection() as c:
        c.execute('UPDATE users SET name=?,timezone=? WHERE id=?',(info.name[:100] or u['name'],info.timezone[:80],u['id']))
        c.execute('''UPDATE settings SET email_opt_in=?,frequency=?,send_time=?,quiet_start=?,quiet_end=?,daily_goal=?,revision_minutes=?,quiz_difficulty=?,learning_style=? WHERE owner_id=?''',(
            int(info.email_opt_in),info.frequency,info.send_time,info.quiet_start,info.quiet_end,info.daily_goal,info.revision_minutes,info.quiz_difficulty,info.learning_style,u['id']))
    return {'ok':True,'email_opt_in':info.email_opt_in,'note':'Opt-in config saved. Automatic sending requires separately configured local worker and valid SMTP; preview never sends.'}

@app.get('/api/settings/email-preview')
def email_preview(frequency:str='daily',u=Depends(user_from_header)):
    if frequency not in {'daily','weekly','important'}:raise HTTPException(422,'Invalid frequency')
    with connection() as c:
        t=rows(c,'''SELECT t.title,t.due_date,s.name subject FROM tasks t JOIN subjects s ON s.id=t.subject_id WHERE t.owner_id=? AND t.status!='completed' ORDER BY t.due_date LIMIT 4''',(u['id'],))
        activity=row(c,'SELECT COALESCE(SUM(minutes),0) minutes FROM time_entries WHERE owner_id=?',(u['id'],))['minutes']
    subject='Your study plan for today' if frequency=='daily' else 'Your weekly learning summary' if frequency=='weekly' else 'Important StudyFlow reminders'
    lines=['Hello '+u['name']+',',subject,'']
    if frequency=='weekly':lines+=['Total recorded study time (all dates): '+str(activity)+' minutes.','']
    if t:lines += [f'- {x["subject"]}: {x["title"]} (due {x["due_date"] or "unscheduled"})' for x in t]
    else:lines.append('No pending tasks. Add a subject or a study task to start planning.')
    lines+=['','Open StudyFlow locally to view your plan.','You can disable email reminders in Account & Settings.']
    return {'subject':subject,'body':'\n'.join(lines),'demo_only':True,'sent':False}

@app.get('/api/privacy/export')
def export_my_data(u=Depends(user_from_header)):
    tables=['subjects','topics','documents','sections','questions','quiz_attempts','quiz_answers','quiz_drafts','tasks','time_entries','availability','interactions','chats','notes','settings']
    result={}
    with connection() as c:
        for name in tables:result[name]=rows(c,f'SELECT * FROM {name} WHERE '+('owner_id' if name!='availability' else 'owner_id')+'=?',(u['id'],))
    # Never include hashes/tokens or stored private file bytes in API JSON.
    for d in result['documents']:
        d.pop('stored_path',None);d.pop('render_path',None)
    return {'student':{'name':u['name'],'email':u['email']},'exported_at':NOW(),'data':result}

class ConfirmDelete(BaseModel):phrase:str
@app.post('/api/privacy/delete-account')
def delete_account(info:ConfirmDelete,u=Depends(user_from_header)):
    if info.phrase!='DELETE MY STUDYFLOW DATA':raise HTTPException(422,'Confirmation phrase mismatch')
    if u['is_demo']:raise HTTPException(403,'The shared fictional demo account cannot be deleted. Create a personal account to test deletion.')
    with connection() as c:
        # sections, question refs and time logs cascade according to the schema.
        c.execute('DELETE FROM users WHERE id=?',(u['id'],))
    shutil.rmtree(ROOT/'data'/'private'/u['id'],ignore_errors=True)
    return {'ok':True}

# ---------- Model Experiments: reuse original Python algorithms on explicit synthetic data ----------
from functools import lru_cache
@lru_cache(maxsize=1)
def lab_models():
    import sys,pandas as pd
    research=ROOT/'legacy_research'
    if str(research) not in sys.path:sys.path.insert(0,str(research))
    from studyflow.mining import run_mining
    from studyflow.recommend import Recommender,evaluate_ranking
    resources=pd.DataFrame(table('resource_catalog'))
    interactions=pd.DataFrame(table('resource_interactions'))
    quizzes=pd.DataFrame(table('quiz_attempts'))
    quizzes['score_percent']=pd.to_numeric(quizzes['score_percent'],errors='coerce')
    rs=resources.rename(columns={'resource_type':'type','difficulty':'level','topic_id':'topics','subject_id':'code'}).copy()
    counts=interactions.resource_id.value_counts()
    rs['popularity']=rs.resource_id.map(counts).fillna(0).astype(float)
    ir=interactions.copy();ir['rating']=ir['signal_weight'].astype(float)+2
    rs_model=Recommender(rs,ir,seed=42)
    eval_scores=evaluate_ranking(rs,ir,top_k=5,n_users=25,seed=42)
    # Real data: synthetic pack; never treat this as a measured education outcome.
    score=quizzes.groupby('student_id')['score_percent'].mean().to_dict()
    median=statistics.median(score.values())
    frame=[]
    for s in table('students'):
        sid=s['student_id']; records=interactions[interactions.student_id==sid]
        times=[str(x)[:10] for x in records.event_at.tolist()]
        frame.append({'student_id':sid,'final_result':'Fail' if score.get(sid,50)<median else 'Pass',
                      'early_assessment_score':score.get(sid,50),'total_clicks':len(records),'active_days':len(set(times)),
                      'activity_events':len(records)})
    students=pd.DataFrame(frame)
    event_df=ir[['student_id','event_type','event_at']].rename(columns={'event_type':'activity_type'}).copy()
    event_df['week']=pd.to_datetime(event_df.event_at).dt.isocalendar().week.astype(int)
    event_df['clicks']=1
    dm=run_mining(students,event_df,seed=42)
    return dm,rs_model,eval_scores

@app.get('/api/lab/experiment')
def lab_experiment(category:str='dm',algorithm:str='Apriori',u=Depends(user_from_header)):
    dm,rec,eval_scores=lab_models()
    provenance={'type':'synthetic_experiment','n_students':48,'seed':42,'warning':'Results are calculated from generated fictional interactions, not real student outcomes or proven recommendation quality.'}
    if category=='dm':
        safe=['K-Means','DBSCAN','PCA','Apriori','Isolation Forest','Random Forest','Logistic Regression','Gradient Boosting']
        if algorithm not in safe:raise HTTPException(422,'Unknown Data Mining algorithm')
        df=dm['features']
        if algorithm=='Apriori':
            rows_out=dm['rules'].head(12).to_dict(orient='records')
            return {'category':category,'algorithm':algorithm,'metrics':[{'label':'Association rules','value':len(dm['rules'])},{'label':'Minimum support','value':'7.5%'},{'label':'Dataset','value':'Synthetic'}],
                    'columns':['antecedent','consequent','support','confidence','lift'],'rows':rows_out,
                    'explanation':'Apriori identifies co-occurring activity types in synthetic per-student weekly baskets. Support is the fraction of baskets containing an itemset; confidence is the conditional fraction; lift compares co-occurrence to chance.',**provenance}
        if algorithm in {'K-Means','DBSCAN','PCA','Isolation Forest'}:
            points=[{'x':round(float(r.pca_x),3),'y':round(float(r.pca_y),3),'cluster':int(r.cluster),'noise':int(r.dbscan_cluster==-1),'anomaly':bool(r.anomaly)} for r in df.head(100).itertuples()]
            metrics=[{'label':'Students','value':len(df)},{'label':'Silhouette (K-Means)','value':round(dm['silhouette'],3)},{'label':'PCA variance PC1','value':round(dm['pca_variance'][0]*100,1)},{'label':'DBSCAN noise','value':dm['dbscan_noise_count']},{'label':'Isolation Forest anomalies','value':dm['anomaly_count']}]
            return {'category':category,'algorithm':algorithm,'metrics':metrics,'points':points,'rows':[],'explanation':'Points are PCA projections of aggregated fictional student interactions. Different models answer different questions. The clusters do not establish learning ability or causal effects.',**provenance}
        cl=dm['classification']
        rows_out=dm['automl_leaderboard'].to_dict(orient='records') if not dm['automl_leaderboard'].empty else []
        return {'category':category,'algorithm':algorithm,'metrics':[{'label':'Selected baseline','value':cl['best_model'] if cl else 'Unavailable'},{'label':'Test F1','value':cl['best_model_test_f1'] if cl else None}],
                'columns':['model','validation_f1','validation_accuracy'],'rows':rows_out,
                'explanation':'The example target is a synthetic low-assessment proxy, not actual university academic risk. Features are trained with leakage-safe holdout; validation is used for model choice, final test for evaluation.',**provenance}
    if category=='rs':
        safe=['Content-Based','Collaborative SVD','Popularity','Hybrid','Association']
        if algorithm not in safe:raise HTTPException(422,'Unknown Recommender Systems algorithm')
        method={'Content-Based':'content','Collaborative SVD':'collaborative','Popularity':'popularity','Hybrid':'hybrid','Association':'association'}[algorithm]
        recs=rec.recommend('data mining Apriori clustering and learning',student_id='U001',method=method,top_k=6,hide_seen=True)
        ranking=[{'title':r['title'],'score':round(float(r['score']),3),'reason':r['reason']} for _,r in recs.iterrows()]
        return {'category':category,'algorithm':algorithm,'metrics':[{'label':'Shared fictional resources','value':len(rec.resources)},{'label':'Synthetic users','value':len(rec.user_map)},{'label':'Holdout users','value':int(eval_scores.iloc[0]['users_evaluated']) if not eval_scores.empty else 0}],
                'columns':list(eval_scores.columns),'rows':eval_scores.to_dict(orient='records'),'recommendations':ranking,
                'explanation':'Compares rankers on within-dataset fictional user-resource interactions only. Holdout HitRate@5 and NDCG@5 are demo evaluation metrics; no OULAD/Coursera cross-identities are fabricated.',**provenance}
    raise HTTPException(422,'Category must be dm or rs')

@app.get('/api/lab/algorithms')
def lab_algorithms(u=Depends(user_from_header)):
    return {'dm':['Apriori','K-Means','DBSCAN','PCA','Isolation Forest','Random Forest','Logistic Regression','Gradient Boosting'],
            'rs':['Hybrid','Content-Based','Collaborative SVD','Popularity','Association'],
            'learning_notes':{'Apriori':'Discover frequent patterns with support and confidence.','PCA':'Transform numerical features to fewer principal components.','K-Means':'Partition data around K centers.','DBSCAN':'Find groups based on local point density.','Hybrid':'Combine content, collaborative and other signals.'}}

@app.get('/api/planner/plan')
def recommended_daily_plan(subject_id:str='all',u=Depends(user_from_header)):
    with connection() as c:
        sid=sorted_subject(c,subject_id,u['id'])
        return plan_for(c,u,sid)

class RevisionStart(BaseModel):
    subject_id:str
    topic_id:str
    planned_minutes:int=Field(default=20,ge=1,le=1440)

class RevisionFinish(BaseModel):
    actual_minutes:int=Field(ge=1,le=1440)
    time_entry_id:Optional[str]=None

@app.post('/api/revision-sessions')
def start_revision(info:RevisionStart,u=Depends(user_from_header)):
    with connection() as c:
        owned(c,'subjects',info.subject_id,u['id'])
        topic=owned(c,'topics',info.topic_id,u['id'])
        if topic['subject_id']!=info.subject_id:raise HTTPException(422,'Topic does not belong to this subject')
        sid=ID()
        c.execute('''INSERT INTO guided_revision_sessions
           (id,owner_id,subject_id,topic_id,status,planned_minutes,started_at) VALUES(?,?,?,?,?,?,?)''',
           (sid,u['id'],info.subject_id,info.topic_id,'in_progress',info.planned_minutes,NOW()))
        return {'id':sid,'status':'in_progress','subject_id':info.subject_id,'topic_id':info.topic_id,'started_at':NOW()}

@app.get('/api/revision-sessions/{session_id}')
def get_revision(session_id:str,u=Depends(user_from_header)):
    with connection() as c:
        record=row(c,'SELECT * FROM guided_revision_sessions WHERE id=? AND owner_id=?',(session_id,u['id']))
        if not record:raise HTTPException(404,'Record not found or unavailable')
        return record

@app.post('/api/revision-sessions/{session_id}/complete')
def complete_revision(session_id:str,info:RevisionFinish,u=Depends(user_from_header),idempotency_key:Optional[str]=Header(default=None)):
    fingerprint=hashlib.sha256(json.dumps(info.model_dump(),sort_keys=True).encode()).hexdigest()
    with connection() as c:
        record=row(c,'SELECT * FROM guided_revision_sessions WHERE id=? AND owner_id=?',(session_id,u['id']))
        if not record:raise HTTPException(404,'Record not found or unavailable')
        keyop='revision_'+session_id
        if idempotency_key:
            if len(idempotency_key)>128:raise HTTPException(422,'Idempotency key too long')
            prior=row(c,'SELECT * FROM request_idempotency WHERE owner_id=? AND operation=? AND idempotency_key=?',(u['id'],keyop,idempotency_key))
            if prior:
                if prior['payload_hash']!=fingerprint:raise HTTPException(409,'Conflicting retry')
                return json.loads(prior['response_json'])
        if record['status']!='in_progress':raise HTTPException(409,'Revision already completed')
        # Revision completion is practice. It is not proof of mastery.
        completed=NOW()
        c.execute('UPDATE guided_revision_sessions SET status=?,actual_minutes=?,completed_at=? WHERE id=?',('completed',info.actual_minutes,completed,session_id))
        # A completed revision alone counts as practice. Actual time is counted
        # only if explicitly linked to an existing owned entry, never generated
        # again from the same duration (avoids double-counting manual/timer logs).
        linked_entry=info.time_entry_id
        if linked_entry:
            entry=owned(c,'time_entries',linked_entry,u['id'])
            linked_task=owned(c,'tasks',entry['task_id'],u['id'])
            if linked_task['subject_id']!=record['subject_id'] or linked_task['topic_id']!=record['topic_id']:
                raise HTTPException(422,'Time entry topic does not match revision')
            if entry.get('source_revision_id'):raise HTTPException(409,'Time entry is already linked to a revision')
            if entry['minutes']!=info.actual_minutes:raise HTTPException(422,'Linked time entry duration differs')
            c.execute('UPDATE time_entries SET source_revision_id=? WHERE id=?',(session_id,linked_entry))
            c.execute('UPDATE guided_revision_sessions SET linked_time_entry_id=? WHERE id=?',(linked_entry,session_id))
        result={'id':session_id,'status':'completed','subject_id':record['subject_id'],'topic_id':record['topic_id'],
           'actual_minutes':info.actual_minutes,'completed_at':completed,'linked_time_entry_id':linked_entry}
        if idempotency_key:c.execute('INSERT INTO request_idempotency VALUES(?,?,?,?,?)',(u['id'],keyop,idempotency_key,fingerprint,json.dumps(result)))
        return result
