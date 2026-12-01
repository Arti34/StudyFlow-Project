"""Screen 1 dashboard read models. All queries are tenant-scoped; no writes here.

Educational recommendations are deterministic, explainable baselines, not validated
predictions of mastery. Keep dashboard and planner using the same allocation engine.
"""
import re, statistics, math
from collections import defaultdict
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
from .db import row, rows


def tz_for(user):
    try: return ZoneInfo(user['timezone'])
    except (KeyError, ValueError): return ZoneInfo('UTC')


def local_dates(user, now=None):
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(tz_for(user))
    today = local.date()
    start = today - timedelta(days=today.weekday())
    return today, start, start+timedelta(days=7)


def utc_time(value):
    if not value: return None
    try:
        dt=datetime.fromisoformat(value.replace('Z','+00:00'))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except (ValueError, TypeError):return None


def entry_days(entry, user):
    """Actual local day attribution; never invent interval for legacy entries."""
    tz=tz_for(user)
    start=utc_time(entry.get('started_at'))
    end=utc_time(entry.get('ended_at'))
    minutes=int(entry['minutes'])
    if start and end and end>start:
        # Split actual elapsed seconds at local-midnight boundaries, DST-safe.
        allocation=defaultdict(float)
        cursor=start
        while cursor<end:
            day=cursor.astimezone(tz).date()
            local_midnight=datetime.combine(day+timedelta(days=1),time.min,tzinfo=tz)
            next_midnight=local_midnight.astimezone(timezone.utc)
            stop=min(end,next_midnight)
            if stop<=cursor:break
            allocation[day.isoformat()]+=(stop-cursor).total_seconds()
            cursor=stop
        total_seconds=sum(allocation.values())
        return {k:minutes*(secs/total_seconds) for k,secs in allocation.items()} if total_seconds else {}
    if entry.get('occurred_on'):
        return {entry['occurred_on']:float(minutes)}
    legacy=utc_time(entry.get('occurred_at'))
    return {legacy.astimezone(tz).date().isoformat():float(minutes)} if legacy else {}


def time_totals(c,user,subject=None):
    entries=rows(c,'''SELECT e.* ,t.subject_id FROM time_entries e
       JOIN tasks t ON t.id=e.task_id AND t.owner_id=e.owner_id
       WHERE e.owner_id=?''',(user['id'],))
    by_day_all=defaultdict(float);by_day_subject=defaultdict(float)
    for entry in entries:
        parts=entry_days(entry,user)
        for d,m in parts.items():
            by_day_all[d]+=m
            if subject is None or subject==entry['subject_id']:
                by_day_subject[d]+=m
    return by_day_all,by_day_subject


def topic_weakness(c,user_id,subject=None):
    # Shared graded-answer evidence with the Learning Profile, not a separate formula.
    from .learning_profile import topic_assessment_stats
    return {(r['subject_id'],r['topic_id']):{'subject_id':r['subject_id'],
        'topic_id':r['topic_id'],'answered':r['assessed_answers'],'wrong':r['incorrect']}
        for r in topic_assessment_stats(c,user_id,subject)}


def task_estimate(task,historical):
    comparable=[h['actual'] for h in historical if h['task_type']==task['task_type'] and h['actual'] and h['actual']>0]
    if len(comparable)>=3:return int(round(statistics.median(comparable))),'historical_median'
    return int(task.get('estimated_minutes') or task.get('planned_minutes') or 20),'task_plan_provisional'


def destination(screen,subject_id,record_id=None,tab=None):
    res={'screen':screen,'subject_id':subject_id}
    if record_id is not None:res['record_id']=record_id
    if tab:res['tab']=tab
    return res


def plan_for(c,user,subject=None, today=None, all_time=None, limit=3):
    today=today or local_dates(user)[0]
    if all_time is None:all_time,_=time_totals(c,user,subject)
    spent=max(0,int(round(all_time.get(today.isoformat(),0))))
    available=row(c,'SELECT available_minutes FROM availability WHERE owner_id=? AND weekday=?',(user['id'],today.weekday()))
    budget=int(available['available_minutes']) if available else 0
    remaining=max(0,budget-spent)
    tasks=rows(c,'''SELECT t.*,s.name subject_name,tp.name topic_name,
          COALESCE((SELECT SUM(e.minutes) FROM time_entries e WHERE e.task_id=t.id AND e.owner_id=t.owner_id),0) actual_minutes
          FROM tasks t JOIN subjects s ON s.id=t.subject_id AND s.owner_id=t.owner_id
          LEFT JOIN topics tp ON tp.id=t.topic_id AND tp.owner_id=t.owner_id
          WHERE t.owner_id=? AND t.status!='completed' AND NOT (t.task_type='assignment' AND t.planned_minutes=0) '''+(' AND t.subject_id=?' if subject else ''),
          [user['id']]+([subject] if subject else []))
    historical=rows(c,'''SELECT t.task_type,SUM(e.minutes) actual FROM tasks t JOIN time_entries e ON e.task_id=t.id
        WHERE t.owner_id=? AND t.status='completed' GROUP BY t.id''',(user['id'],))
    weak=topic_weakness(c,user['id'],subject)
    priority=[]
    for t in tasks:
        try: days=(date.fromisoformat(t['due_date'])-today).days if t['due_date'] else None
        except ValueError:days=None
        urgent=0 if days is None else 100 if days<0 else 85 if days<=3 else 30 if days<=7 else 4
        mistakes=int((weak.get((t['subject_id'],t['topic_id'])) or {}).get('wrong') or 0)
        scheduled=25 if t['task_type']=='revision' and days is not None and days<=0 else 0
        score=urgent+scheduled+min(30,mistakes*5)+int(t.get('priority') or 2)*3
        if days is not None:
            why=('Overdue by '+str(-days)+' days' if days<0 else 'Due today' if days==0 else 'Due in '+str(days)+' days')
        elif mistakes:why=f'{mistakes} incorrect quiz answers on this topic'
        else:why='Saved study task priority'
        est,source=task_estimate(t,historical)
        unspent=max(1,est-int(t['actual_minutes']))
        kind='assignment' if t['task_type']=='assignment' else 'revision' if t['task_type']=='revision' else 'task'
        priority.append((score,t['due_date'] or '9999',t['id'],{
          'id':'action_task_'+t['id'],'kind':kind,'subject_id':t['subject_id'],'task_id':t['id'],
          'topic_id':t['topic_id'],'title':t['title'],'estimated_minutes':est,'work_remaining_estimate_minutes':unspent,
          'estimation_source':source,'why':why,
          'destination':destination('ask-studyflow',t['subject_id'],t['topic_id']) if kind=='revision' and t['topic_id'] else destination('study-planner',t['subject_id'],t['id'],'tasks')}))
    # Weak-topic quiz suggestions are candidate activities, not evidence of mastery.
    topic_map={(x['subject_id'],x['id']):x for x in rows(c,'SELECT * FROM topics WHERE owner_id=? AND archived_at IS NULL'+(' AND subject_id=?' if subject else ''),[user['id']]+([subject] if subject else []))}
    task_topics={(x['subject_id'],x['topic_id']) for x in tasks if x['topic_id']}
    for (sid,tid),w in weak.items():
        if (sid,tid) in task_topics or (sid,tid) not in topic_map or (w['wrong'] or 0)<2:continue
        t=topic_map[(sid,tid)]
        priority.append((18+min(30,w['wrong']*5),'9999',tid,{
          'id':'action_quiz_'+tid,'kind':'quiz','subject_id':sid,'topic_id':tid,
          'title':'Practice '+t['name'],'estimated_minutes':20,'work_remaining_estimate_minutes':20,
          'estimation_source':'practice_default','why':f'{w["wrong"]} incorrect answers suggest more practice',
          'destination':destination('smart-quiz',sid,tid)}))
    priority.sort(key=lambda x:(-x[0],x[1],x[2]))
    suggested=[];unallocated=remaining
    for _,_,_,entry in priority:
        if len(suggested)>=limit or unallocated<1:break
        allocate=min(unallocated,entry['work_remaining_estimate_minutes'])
        if allocate<1:continue
        entry={**entry,'recommended_block_minutes':allocate,
            'is_partial_block':allocate<entry['work_remaining_estimate_minutes']}
        suggested.append(entry);unallocated-=allocate
    total=sum(x['recommended_block_minutes'] for x in suggested)
    return {'daily_available_minutes':budget,'spent_today_minutes':spent,
        'remaining_capacity_minutes':remaining,'suggested_minutes':total,'suggestions':suggested,
        'available_minutes':budget,'planned_block_minutes':total,'remaining_minutes':remaining-total,
        'explanation':'Explainable deadline, revision and weakness ranking; remaining availability applies across all subjects.'}


def dashboard_for(c,user,subject=None):
    today,start,next_week=local_dates(user)
    all_time,filtered_time=time_totals(c,user,subject)
    subjects=rows(c,'''SELECT s.id,s.name,s.code,
       (SELECT COUNT(*) FROM topics t WHERE t.subject_id=s.id AND t.owner_id=s.owner_id AND t.archived_at IS NULL) topic_count,
       (SELECT COUNT(*) FROM documents d WHERE d.subject_id=s.id AND d.owner_id=s.owner_id) material_count
       FROM subjects s WHERE s.owner_id=? ORDER BY CASE WHEN s.code='DM' THEN 0 ELSE 1 END,s.name''',(user['id'],))
    args=[user['id']]+([subject] if subject else [])
    sub_where=(' AND subject_id=?' if subject else '')
    quizzes=rows(c,'''SELECT id,subject_id,score,submitted_at FROM quiz_attempts
          WHERE owner_id=? AND status='submitted' AND score IS NOT NULL'''+sub_where+''' ORDER BY submitted_at DESC,id DESC LIMIT 5''',args)
    latest=None
    if quizzes:
        q=quizzes[0]
        latest={'attempt_id':q['id'],'subject_id':q['subject_id'],'score_pct':q['score'],
          'submitted_at':q['submitted_at'],'destination':destination('quiz-review',q['subject_id'],q['id'])}
    # Qualifying practice events must refer to a real owned topic, and occur this week.
    practiced=set();tz=tz_for(user)
    quiz_events=rows(c,'''SELECT a.subject_id,q.topic_id,a.submitted_at
       FROM quiz_attempts a JOIN quiz_answers ans ON ans.attempt_id=a.id AND ans.owner_id=a.owner_id
       JOIN questions q ON q.id=ans.question_id AND q.owner_id=a.owner_id
       JOIN topics tp ON tp.id=q.topic_id AND tp.owner_id=a.owner_id AND tp.subject_id=a.subject_id AND tp.archived_at IS NULL
       WHERE a.owner_id=? AND a.status IN ('submitted','review_needed') AND a.submitted_at IS NOT NULL'''+(' AND a.subject_id=?' if subject else ''),args)
    for x in quiz_events:
        timestamp=utc_time(x['submitted_at'])
        if timestamp and start<=timestamp.astimezone(tz).date()<next_week:practiced.add((x['subject_id'],x['topic_id']))
    completed_tasks=rows(c,'''SELECT t.subject_id,t.topic_id,t.completed_at FROM tasks t
       JOIN topics tp ON tp.id=t.topic_id AND tp.owner_id=t.owner_id AND tp.subject_id=t.subject_id AND tp.archived_at IS NULL
       WHERE t.owner_id=? AND t.task_type='revision' AND t.status='completed' AND t.completed_at IS NOT NULL'''+(' AND t.subject_id=?' if subject else ''),args)
    for x in completed_tasks:
        timestamp=utc_time(x['completed_at'])
        if timestamp and start<=timestamp.astimezone(tz).date()<next_week:practiced.add((x['subject_id'],x['topic_id']))
    revisions=rows(c,'''SELECT id,subject_id,topic_id,completed_at FROM guided_revision_sessions
       WHERE owner_id=? AND status='completed' AND completed_at IS NOT NULL'''+sub_where,args)
    for x in revisions:
        timestamp=utc_time(x['completed_at'])
        if timestamp and start<=timestamp.astimezone(tz).date()<next_week:practiced.add((x['subject_id'],x['topic_id']))
    plan=plan_for(c,user,subject,today,all_time)
    # Time graph includes only local dates this week, including unrecorded days at zero.
    daily=[{'local_date':(start+timedelta(days=i)).isoformat(),
            'minutes':round(filtered_time.get((start+timedelta(days=i)).isoformat(),0),1)} for i in range(7)]
    weekly=round(sum(r['minutes'] for r in daily))
    attention=[];deadline=[];actions=[]
    tasks=rows(c,'''SELECT t.*,s.name subject_name FROM tasks t JOIN subjects s ON s.id=t.subject_id
       WHERE t.owner_id=? AND t.status!='completed' AND NOT (t.task_type='assignment' AND t.planned_minutes=0) '''+(' AND t.subject_id=?' if subject else ''),args)
    for task in tasks:
        try:due=date.fromisoformat(task['due_date']) if task['due_date'] else None
        except ValueError:due=None
        item={'task_id':task['id'],'subject_id':task['subject_id'],'title':task['title'],'due_date':task['due_date'],
            'status':task['status'],'task_type':task['task_type'],'subject_name':task['subject_name'],
            'destination':destination('study-planner',task['subject_id'],task['id'],'tasks')}
        if due:
            deadline.append(item)
            days=(due-today).days
            if days<=3:
                attention.append({**item,'id':task['id'],'kind':'overdue' if days<0 else 'due_soon',
                    'why':('Overdue by '+str(-days)+' calendar days') if days<0 else ('Due today' if days==0 else f'Due in {days} calendar days')})
        elif task['task_type']=='revision':
            # Undated revision is not a due obligation and cannot generate a false alert.
            pass
    deadline.sort(key=lambda x:(x['due_date'],x['task_id']))
    attention.sort(key=lambda x:(0 if x['kind']=='overdue' else 1,x['due_date'] or '9999',x['id']))
    alert_count=len(attention)
    subject_cards=[]
    for sub in (subjects if subject is None else [x for x in subjects if x['id']==subject]):
        total=sub['topic_count']
        mapped=row(c,'''SELECT COUNT(DISTINCT t.id) n FROM topics t JOIN sections se ON se.topic_id=t.id AND se.owner_id=t.owner_id
             JOIN documents d ON d.id=se.document_id AND d.owner_id=t.owner_id AND d.subject_id=t.subject_id
             WHERE t.owner_id=? AND t.subject_id=? AND t.archived_at IS NULL AND d.processing_status IN ('ready','processed','text_only_slides') AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version) ''',(user['id'],sub['id']))
        covered=(mapped or {}).get('n') or 0
        subject_cards.append({**sub,'syllabus_coverage_pct':round(100*covered/total) if total else None,
            'destination':destination('my-subjects',sub['id'],sub['id'])})
    activity=[]
    for x in rows(c,'''SELECT a.id,a.subject_id,a.submitted_at occurred_at,'quiz_submitted' kind
        FROM quiz_attempts a WHERE a.owner_id=? AND a.status IN ('submitted','review_needed') AND a.submitted_at IS NOT NULL'''+sub_where,args):
        activity.append({'id':'quiz_'+x['id'],'kind':x['kind'],'subject_id':x['subject_id'],'record_id':x['id'],
          'title':'Quiz submitted','occurred_at':x['occurred_at'],'destination':destination('quiz-review',x['subject_id'],x['id'])})
    for x in rows(c,'''SELECT id,subject_id,completed_at occurred_at FROM tasks WHERE owner_id=? AND status='completed' AND completed_at IS NOT NULL'''+sub_where,args):
        activity.append({'id':'task_'+x['id'],'kind':'task_completed','subject_id':x['subject_id'],'record_id':x['id'],
          'title':'Study task completed','occurred_at':x['occurred_at'],'destination':destination('study-planner',x['subject_id'],x['id'],'tasks')})
    for x in rows(c,'''SELECT e.id,t.subject_id,e.occurred_at FROM time_entries e JOIN tasks t ON t.id=e.task_id
         WHERE e.owner_id=?'''+(' AND t.subject_id=?' if subject else ''),args):
        activity.append({'id':'time_'+x['id'],'kind':'study_time_logged','subject_id':x['subject_id'],'record_id':x['id'],
          'title':'Study time recorded','occurred_at':x['occurred_at'],'destination':destination('time-entry',x['subject_id'],x['id'])})
    for x in rows(c,'''SELECT id,subject_id,title,created_at FROM documents WHERE owner_id=?'''+sub_where,args):
        activity.append({'id':'doc_'+x['id'],'kind':'document_uploaded','subject_id':x['subject_id'],'record_id':x['id'],
          'title':'Uploaded '+x['title'],'occurred_at':x['created_at'],'destination':destination('my-subjects',x['subject_id'],x['id'],'materials')})
    for x in revisions:
        activity.append({'id':'revision_'+x['id'],'kind':'guided_revision_completed',
          'subject_id':x['subject_id'],'record_id':x['id'],'title':'Guided revision finished','occurred_at':x['completed_at'],
          'destination':destination('revision-session',x['subject_id'],x['id'])})
    activity.sort(key=lambda x:(x['occurred_at'] or '',x['id']),reverse=True)
    return {'meta':{'as_of':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
             'timezone':user.get('timezone') or 'UTC','selected_subject_id':subject or 'all','is_demo':bool(user['is_demo'])},
       'subject_filter':[{'id':s['id'],'name':s['name'],'code':s['code']} for s in subjects],
       'kpis':{'latest_quiz':latest,'study_time_this_week':{'minutes':weekly,'week_start':start.isoformat(),'week_end_exclusive':next_week.isoformat()},
         'topics_practiced_this_week':{'count':len(practiced)},
         'suggested_study_time_today':{'minutes':plan['suggested_minutes'],'daily_available_minutes':plan['daily_available_minutes'],
            'spent_today_minutes':plan['spent_today_minutes'],'remaining_capacity_minutes':plan['remaining_capacity_minutes']}},
       'attention_needed':attention[:5],'attention_total_count':alert_count,
       'next_best_actions':plan['suggestions'],
       'learning_trend':{'quiz_points':[{'attempt_id':q['id'],'subject_id':q['subject_id'],
           'submitted_at':q['submitted_at'],'score_pct':q['score']} for q in reversed(quizzes)],'study_time_points':daily},
       'my_subjects':subject_cards[:3],
       'upcoming_deadlines':deadline[:5],
       'recommended_resources':[],
       'recent_activity':activity[:5],
       'quick_actions':['upload','quiz','timer','tutor']}


def search_for(c,user,subject,q,limit=10):
    needle=q.strip()
    if len(needle)<2 or len(needle)>100:raise ValueError('Enter 2 to 100 search characters')
    term='%'+needle.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
    p=[user['id']]+([subject] if subject else [])
    clause=(' AND subject_id=?' if subject else '')
    found=[]
    for s in rows(c,'SELECT id,name,code FROM subjects WHERE owner_id=?'+(' AND id=?' if subject else ''),p):
        if needle.casefold() in (s['name']+' '+s['code']).casefold():
            found.append({'type':'subject','id':s['id'],'title':s['name'],'subject_id':s['id'],'subject_name':s['name'],
             'destination':destination('my-subjects',s['id'],s['id'])})
    topics=rows(c,'''SELECT t.id,t.name,t.description,t.subject_id,s.name subject_name FROM topics t JOIN subjects s ON s.id=t.subject_id
         WHERE t.owner_id=? AND t.archived_at IS NULL'''+(' AND t.subject_id=?' if subject else ''),p)
    for t in topics:
        if needle.casefold() in (t['name']+' '+t['description']).casefold():
            found.append({'type':'topic','id':t['id'],'title':t['name'],'subject_id':t['subject_id'],'subject_name':t['subject_name'],
              'destination':destination('my-subjects',t['subject_id'],t['id'],'roadmap')})
    docs=rows(c,'''SELECT d.id,d.title,d.subject_id,s.name subject_name FROM documents d JOIN subjects s ON s.id=d.subject_id
         WHERE d.owner_id=? AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version)'''+(' AND d.subject_id=?' if subject else ''),p)
    doc_ids=set()
    for d in docs:
        if needle.casefold() in d['title'].casefold():
            found.append({'type':'document','id':d['id'],'title':d['title'],'subject_id':d['subject_id'],
              'subject_name':d['subject_name'],'destination':destination('my-subjects',d['subject_id'],d['id'],'materials')})
            doc_ids.add(d['id'])
    # Owner-joined FTS5 content search: never return a hit without matching ownership.
    # FTS query tokens are quoted and constrained to safe letters/digits, preventing
    # invalid FTS operators or user-controlled SQL fragments.
    tokens=re.findall(r'[^\W_]+',needle,flags=re.UNICODE)
    sections=[]
    if tokens:
        expression=' '.join('"'+token.replace('"','')+'"*' for token in tokens[:8])
        sections=rows(c,'''SELECT se.document_id,se.section_no,se.content,d.title,d.subject_id,s.name subject_name
          FROM sections_fts JOIN sections se ON se.id=sections_fts.section_id
              AND se.owner_id=sections_fts.owner_id
          JOIN documents d ON d.id=se.document_id AND d.owner_id=se.owner_id
          JOIN subjects s ON s.id=d.subject_id AND s.owner_id=d.owner_id
          WHERE sections_fts.owner_id=? AND sections_fts MATCH ? AND NOT EXISTS(SELECT 1 FROM documents newer WHERE newer.document_group_id=d.document_group_id AND newer.version>d.version)'''+(' AND d.subject_id=?' if subject else '')+' LIMIT 80',
          [user['id'],expression]+([subject] if subject else []))
    for section in sections:
        if section['document_id'] in doc_ids:continue
        position=section['content'].casefold().find(needle.casefold())
        if position<0:position=0
        fragment=section['content'][max(0,position-40):position+120].replace('\n',' ')
        found.append({'type':'document','id':section['document_id'],'title':section['title'],
          'subject_id':section['subject_id'],'subject_name':section['subject_name'],
          'section_no':section['section_no'],'snippet':fragment,
          'destination':{**destination('my-subjects',section['subject_id'],section['document_id'],'materials'),
                          'section_no':section['section_no']}})
        doc_ids.add(section['document_id'])
    # stable deterministic type ranking; no duplicate document hits
    order={'subject':0,'topic':1,'document':2}
    found.sort(key=lambda x:(order[x['type']],x['title'].casefold(),x['id']))
    return {'query':needle,'selected_subject_id':subject or 'all','total':len(found),'results':found[:limit]}
