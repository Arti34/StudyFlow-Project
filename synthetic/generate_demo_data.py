"""Reproducible, fictional StudyFlow AI demo dataset; no personal or copyrighted information."""
import csv, random, json, textwrap
from pathlib import Path
from datetime import date, datetime, timedelta
from collections import defaultdict

BASE=Path(__file__).resolve().parent
OUT=BASE/'data'; DOCS=BASE/'docs'; RDIR=BASE/'resources'
for path in (OUT,DOCS,RDIR): path.mkdir(parents=True, exist_ok=True)
R=random.Random(2562026)
TODAY=date(2026,11,29)
N_STUDENTS=48
COURSES={
 'DM':('Data Mining',[
 ('Exploratory Data Analysis','Explore and visualize data distributions, missing values, and patterns.'),
 ('K-Means Clustering','Partition numerical observations into K groups by minimizing within-cluster squared distances.'),
 ('DBSCAN','Identify dense clusters and noise using neighborhood density without fixing the number of clusters.'),
 ('Apriori Association Rules','Discover frequent itemsets with minimum support, then form rules measured by confidence and lift.'),
 ('Principal Component Analysis','Project centered numerical data onto orthogonal directions capturing high variance.'),
 ('Anomaly Detection','Identify unusual observations using methods such as Isolation Forest.')]),
 'RS':('Recommender Systems',[
 ('Content-Based Filtering','Recommend resources whose content attributes match a learner profile.'),
 ('TF-IDF and Cosine Similarity','Represent text by term-weighted vectors and rank items using vector similarity.'),
 ('Collaborative Filtering','Learn user-item preferences from shared interaction patterns.'),
 ('Hybrid Recommendation','Combine content, interactions, constraints and popularity signals.'),
 ('Recommendation Evaluation','Evaluate ranking quality with Precision at K, Recall at K and NDCG at K.'),
 ('Cold Start','Provide relevant recommendations when a new user or item has little interaction history.')]),
 'ML':('Machine Learning',[
 ('Train-Test Split','Hold out unseen examples to estimate model performance.'),
 ('Logistic Regression','Estimate class probabilities using a linear model and logistic link.'),
 ('Random Forest','Aggregate decision trees trained on bootstrapped data with randomized features.'),
 ('Gradient Boosting','Build an ensemble sequentially to correct prior prediction errors.'),
 ('Feature Engineering','Transform raw columns into useful predictors without target leakage.'),
 ('Model Metrics','Choose appropriate metrics such as F1 and ROC-AUC for classification.')]),
 'AI':('Applied AI',[
 ('Retrieval-Augmented Generation','Retrieve relevant documents and condition model responses on source evidence.'),
 ('Prompt Design','Write clear instructions, delimit source text, and constrain output formats.'),
 ('Embeddings','Map text into numerical vectors so similarity can be compared.'),
 ('Agent Tools','Route bounded tasks through explicit tools with permissions and validation.'),
 ('Model Evaluation','Use representative test cases to assess accuracy, groundedness and failures.'),
 ('AI Safety','Manage unsafe input, sensitive information and untrusted retrieved content.')]),
 'DB':('Database Systems',[
 ('Relational Modeling','Organize entities, attributes and keys into relational tables.'),
 ('SQL Joins','Combine related records using explicit joining conditions.'),
 ('Normalization','Reduce update anomalies by selecting suitable relational dependencies.'),
 ('Transactions','Preserve database consistency with atomic and isolated changes.'),
 ('Query Optimization','Reduce database query cost with indexes and appropriate execution plans.'),
 ('Data Warehousing','Organize analytical facts and dimensions for reporting.')]),
}

def write(name,rows):
    path=OUT/(name+'.csv')
    if not rows: raise ValueError('no rows '+name)
    fields=list(rows[0].keys())
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    print(f'{name}.csv: {len(rows)} rows')

subjects=[dict(subject_id=code,subject_name=name,code=code,provenance='synthetic') for code,(name,topics) in COURSES.items()]
topics=[]; topic_ids={}; topic_def={}
for code,(_,arr) in COURSES.items():
 for idx,(title,desc) in enumerate(arr,1):
    tid=f'{code}-T{idx:02d}'
    topics.append(dict(topic_id=tid,subject_id=code,topic_name=title,sort_order=idx,syllabus_week=idx+1,topic_description=desc,provenance='synthetic'))
    topic_ids[(code,idx)]=tid; topic_def[tid]=desc
students=[];enrollments=[];documents=[];sections=[];questions=[];attempts=[];answers=[];tasks=[];sessions=[];availability=[];notifications=[];resources=[];interactions=[]
student_enroll={}; student_doc={};student_subject_topics={}
for i in range(1,N_STUDENTS+1):
    sid=f'U{i:03d}'
    students.append(dict(student_id=sid,display_name=f'Demo Student {i:03d}',email=f'demo{i:03d}@example.invalid',timezone='America/Los_Angeles',account_type='fictional_demo',created_at=str(TODAY-timedelta(days=180)),provenance='synthetic'))
    enrolled=['DM','RS'] if i<=8 else R.sample(list(COURSES),k=R.choice([2,2,3]))
    student_enroll[sid]=enrolled
    for sub in enrolled:
        enrollments.append(dict(enrollment_id=f'E-{sid}-{sub}',student_id=sid,subject_id=sub,enrolled_on='2026-09-01',provenance='synthetic'))
        student_subject_topics[(sid,sub)]=[topic_ids[(sub,j)] for j in range(1,7)]
        docid=f'D-{sid}-{sub}'
        student_doc[(sid,sub)]=docid
        filename=f'{sid}_{sub}_lecture_notes.md'
        docpath=DOCS/filename
        body=[f'# {COURSES[sub][0]} - fictional demo lecture notes',f'Owner: {sid}', '', 'NOTE: Fictional, original study notes for testing only. Not a real course upload.','']
        for j,(tname,tdesc) in enumerate(COURSES[sub][1],1):
            tid=topic_ids[(sub,j)]
            body.extend([f'## Section {j}: {tname}',tdesc,'Learning check: Explain the concept in your own words and identify a practical example.',''])
            sections.append(dict(section_id=f'S-{docid}-{j}',document_id=docid,topic_id=tid,section_number=j,heading=tname,text_excerpt=tdesc,source_label=f'Section {j}',provenance='synthetic'))
        docpath.write_text('\n'.join(body),encoding='utf-8')
        documents.append(dict(document_id=docid,owner_student_id=sid,subject_id=sub,document_title=f'{COURSES[sub][0]} Demo Lecture Notes',document_type='demo_markdown',version=1,local_path=f'docs/{filename}',uploaded_at='2026-09-01T09:00:00',processing_status='processed',provenance='synthetic'))
    for wd in range(7):
        minutes=R.choice([0,30,45,60,75,90,120,150]) if wd<5 else R.choice([60,90,120,180])
        availability.append(dict(student_id=sid,weekday=wd,available_minutes=minutes,provenance='synthetic'))
    notifications.append(dict(student_id=sid,email_opt_in='false',frequency='off',local_send_time='19:00',timezone='America/Los_Angeles',quiet_hours_start='22:00',quiet_hours_end='07:00',provenance='synthetic'))

# Shared, original, public-for-demo educational resources (not uploads).
for sub,(_,arr) in COURSES.items():
 for j,(title,desc) in enumerate(arr,1):
    tid=topic_ids[(sub,j)]
    for kind in ['explainer','practice_guide']:
        rid=f'R-{tid}-{kind[:2].upper()}'
        path=f'resources/{rid}.md'
        (BASE/path).write_text(f'# {title}: {kind.replace("_"," ").title()}\n\n{desc}\n\nPractice prompt: Describe one practical situation where this concept is useful.\n\n*Original fictional StudyFlow demo resource.*\n',encoding='utf-8')
        resources.append(dict(resource_id=rid,subject_id=sub,topic_id=tid,title=f'{title} - {kind.replace("_"," ").title()}',resource_type=kind,difficulty=R.choice(['beginner','intermediate']),description=desc,local_path=path,provenance='synthetic'))

# Question bank: concrete, self-contained comparison questions with authored descriptions.
question_ids={}
for sub,(_,arr) in COURSES.items():
  for idx,(title,desc) in enumerate(arr,1):
    tid=topic_ids[(sub,idx)]
    others=[(j,t,d) for j,(t,d) in enumerate(arr,1) if j!=idx]
    chosen=R.sample(others,3)
    options=[desc]+[d for _,_,d in chosen]
    R.shuffle(options)
    correct='ABCD'[options.index(desc)]
    qid=f'Q-{tid}'
    questions.append(dict(question_id=qid,subject_id=sub,topic_id=tid,question_type='single_choice',question_text=f'Which description best matches {title}?',option_a=options[0],option_b=options[1],option_c=options[2],option_d=options[3],correct_option=correct,explanation=f'{title}: {desc}',difficulty='beginner',provenance='synthetic_curated'))
    question_ids[tid]=qid

# Build correlated, plausible time and quiz engagement records. Hidden latent factors are not exported.
for i in range(1,N_STUDENTS+1):
 sid=f'U{i:03d}'
 engagement=R.uniform(0.45,0.95)
 base_ability=R.uniform(0.48,0.86)
 for sub in student_enroll[sid]:
    tids=student_subject_topics[(sid,sub)]; docid=student_doc[(sid,sub)]
    taskids=[]
    for t in range(R.randint(7,13)):
        tid=R.choice(tids); index=tids.index(tid)+1
        taskid=f'T-{sid}-{sub}-{t+1:02d}'
        created=TODAY-timedelta(days=R.randint(9,65)); due=created+timedelta(days=R.randint(2,14))
        planned=R.choice([25,40,60,75,90,120,150])
        kind=R.choice(['assignment','revision','practice','reading'])
        status='completed' if due < TODAY and R.random()<engagement else ('in_progress' if R.random()<0.30 else 'not_started')
        est=max(15,round(planned*R.uniform(0.85,1.25)/5)*5)
        taskids.append(taskid)
        complete_on=due-timedelta(days=R.randint(0,2)) if status=='completed' else None
        tasks.append(dict(task_id=taskid,student_id=sid,subject_id=sub,topic_id=tid,task_type=kind,title=f'{kind.title()}: {COURSES[sub][1][index-1][0]}',created_at=str(created),due_date=str(due),planned_minutes=planned,estimated_minutes=est,priority=R.choice(['high','medium','low']),status=status,completed_at=str(complete_on) if complete_on else '',provenance='synthetic'))
        if status in ('completed','in_progress'):
            actual_total=max(10,round(planned*R.uniform(0.55,1.55)/5)*5)
            if status=='in_progress': actual_total=max(10,round(actual_total*.6/5)*5)
            parts=R.randint(1,3)
            remaining=actual_total
            for z in range(parts):
                mins=remaining if z==parts-1 else max(5,round(remaining/(parts-z)*R.uniform(.75,1.10)/5)*5)
                mins=min(mins,remaining)
                remaining-=mins
                sessions.append(dict(session_id=f'SES-{taskid}-{z+1}',student_id=sid,task_id=taskid,entry_type=R.choice(['timer','manual']),started_at=f'{(complete_on if complete_on else min(due,TODAY-timedelta(days=1)))}T{9+z:02d}:00:00',actual_minutes=mins,provenance='synthetic'))
    nquiz=R.randint(3,6)
    for a in range(nquiz):
        a_date=TODAY-timedelta(days=R.randint(0,66))
        attempted=R.sample(tids,k=R.choice([3,4,5]))
        aid=f'A-{sid}-{sub}-{a+1:02d}'
        total=0
        for qidx,tid in enumerate(attempted,1):
            qid=question_ids[tid]
            q=next(q for q in questions if q['question_id']==qid)
            # Correlated with engagement, but fictional and not a real prediction label.
            success=min(.95,max(.12,base_ability*.65+engagement*.25+R.uniform(-.19,.19)))
            is_correct=R.random()<success
            selected=q['correct_option'] if is_correct else R.choice([v for v in 'ABCD' if v!=q['correct_option']])
            total+=int(is_correct)
            source_sec=tids.index(tid)+1
            answers.append(dict(answer_id=f'ANS-{aid}-{qidx}',attempt_id=aid,question_id=qid,selected_option=selected,correct_option=q['correct_option'],is_correct=str(is_correct).lower(),max_points=1,earned_points=int(is_correct),source_document_id=docid,source_section=f'Section {source_sec}',feedback=q['explanation'],review_status='graded',provenance='synthetic'))
        attempts.append(dict(attempt_id=aid,student_id=sid,subject_id=sub,mode=R.choice(['practice','practice','mock_exam']),started_at=f'{a_date}T10:00:00',submitted_at=f'{a_date}T10:20:00',question_count=len(attempted),earned_points=total,max_points=len(attempted),score_percent=round(total/len(attempted)*100,2),status='submitted',provenance='synthetic'))
    sub_resources=[rr for rr in resources if rr['subject_id']==sub]
    for v in range(R.randint(10,27)):
        rr=R.choice(sub_resources)
        event_type=R.choices(['view','bookmark','complete','dislike'],weights=[6,3,2,1])[0]
        days_back=R.randint(1,65)
        interactions.append(dict(interaction_id=f'I-{sid}-{sub}-{v+1:02d}',student_id=sid,resource_id=rr['resource_id'],event_type=event_type,event_at=f'{TODAY-timedelta(days=days_back)}T{R.randint(8,21):02d}:{R.choice([0,15,30,45]):02d}:00',signal_weight={'view':1,'bookmark':2,'complete':3,'dislike':-2}[event_type],provenance='synthetic'))

all_tables={
 'students':students,'subjects':subjects,'enrollments':enrollments,'syllabus_topics':topics,
 'documents':documents,'document_sections':sections,'questions':questions,
 'quiz_attempts':attempts,'quiz_answers':answers,'study_tasks':tasks,'study_sessions':sessions,
 'weekly_availability':availability,'notification_settings':notifications,
 'resource_catalog':resources,'resource_interactions':interactions}
for table,rows in all_tables.items():write(table,rows)
(BASE/'manifest.json').write_text(json.dumps({'dataset_name':'StudyFlow AI Fictional Demonstration Data','synthetic':True,'version':'1.0.0','seed':2562026,'as_of_date':str(TODAY),'students':N_STUDENTS,'tables':{name:len(rows) for name,rows in all_tables.items()},'warnings':['All records, student identities, and quiz activity are synthetic.','Not appropriate evidence of real student learning outcomes or model accuracy.','Demo emails use example.invalid and cannot receive messages.','Educational markdown notes are illustrative and are not actual PPT/PDF slides.']},indent=2),encoding='utf-8')
print('Generated deterministic synthetic data. No real identities, proprietary course slides, or credentials.')
