"""Validate fictional demo CSV relational integrity and source access boundaries."""
from pathlib import Path
from collections import defaultdict
import csv, json
B=Path(__file__).resolve().parent

def load(s):
 with (B/'data'/f'{s}.csv').open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
D={n:load(n) for n in ['students','subjects','enrollments','syllabus_topics','documents','document_sections','questions','quiz_attempts','quiz_answers','study_tasks','study_sessions','weekly_availability','notification_settings','resource_catalog','resource_interactions']}

def indexed(t,id):
 values=[r[id] for r in D[t]]
 assert len(values)==len(set(values)),f'duplicate {t}.{id}'
 return {v:r for v,r in zip(values,D[t])}
S=indexed('students','student_id'); C=indexed('subjects','subject_id'); E=indexed('enrollments','enrollment_id'); T=indexed('syllabus_topics','topic_id'); Doc=indexed('documents','document_id'); Sec=indexed('document_sections','section_id'); Q=indexed('questions','question_id'); A=indexed('quiz_attempts','attempt_id'); QA=indexed('quiz_answers','answer_id'); Task=indexed('study_tasks','task_id'); Sess=indexed('study_sessions','session_id'); Res=indexed('resource_catalog','resource_id'); I=indexed('resource_interactions','interaction_id')

def enrollment(student,subject):return any(e['student_id']==student and e['subject_id']==subject for e in E.values())
for e in E.values():assert e['student_id'] in S and e['subject_id'] in C
for t in T.values():assert t['subject_id'] in C
for doc in Doc.values():
 assert doc['owner_student_id'] in S and doc['subject_id'] in C
 assert enrollment(doc['owner_student_id'],doc['subject_id'])
 assert (B/doc['local_path']).is_file()
for section in Sec.values():
 assert section['document_id'] in Doc and section['topic_id'] in T
 assert Doc[section['document_id']]['subject_id']==T[section['topic_id']]['subject_id']
for q in Q.values():assert q['subject_id']==T[q['topic_id']]['subject_id'] and q['correct_option'] in 'ABCD'
for a in A.values():
 assert a['student_id'] in S and a['subject_id'] in C and enrollment(a['student_id'],a['subject_id'])
 qa=[x for x in QA.values() if x['attempt_id']==a['attempt_id']]
 assert len(qa)==int(a['question_count'])
 assert sum(int(x['earned_points']) for x in qa)==int(a['earned_points'])
 assert round(100*int(a['earned_points'])/int(a['max_points']),2)==float(a['score_percent'])
for ans in QA.values():
 a=A[ans['attempt_id']]; q=Q[ans['question_id']];doc=Doc[ans['source_document_id']]
 assert a['subject_id']==q['subject_id']
 assert a['student_id']==doc['owner_student_id'] and a['subject_id']==doc['subject_id']
 assert ans['correct_option']==q['correct_option']
 assert (ans['correct_option']==ans['selected_option'])==(ans['is_correct']=='true')
 assert int(ans['earned_points'])==int(ans['is_correct']=='true')
 assert any(x['document_id']==doc['document_id'] and x['topic_id']==q['topic_id'] and x['source_label']==ans['source_section'] for x in Sec.values())
for task in Task.values():
 assert task['student_id'] in S and enrollment(task['student_id'],task['subject_id'])
 assert T[task['topic_id']]['subject_id']==task['subject_id']
 assert int(task['planned_minutes'])>0 and int(task['estimated_minutes'])>0
 assert (task['status']=='completed')==bool(task['completed_at'])
for sess in Sess.values():
 task=Task[sess['task_id']]
 assert sess['student_id']==task['student_id'] and int(sess['actual_minutes'])>0
 if task['completed_at']:
  assert sess['started_at'][:10]<=task['completed_at'],('session after completion',sess['session_id'])
for r in Res.values():
 assert T[r['topic_id']]['subject_id']==r['subject_id'] and (B/r['local_path']).is_file()
for inter in I.values():
 assert inter['student_id'] in S and inter['resource_id'] in Res
 assert enrollment(inter['student_id'],Res[inter['resource_id']]['subject_id'])
for a in D['weekly_availability']:
 assert a['student_id'] in S and 0<=int(a['weekday'])<7 and 0<=int(a['available_minutes'])<=1440
for n in D['notification_settings']:
 assert n['student_id'] in S and n['email_opt_in']=='false' and n['frequency']=='off'
assert len(D['weekly_availability'])==7*len(S)
assert all(s['email'].endswith('@example.invalid') for s in S.values())
print(f'PASS: {len(S)} fictional students, {len(E)} student-subject enrollments, {len(A)} scored quizzes, {len(Task)} tasks, {len(Sess)} valid study sessions, {len(I)} interactions.')
print('PASS: question-scoring consistency, source ownership, documents on disk, all foreign keys, email disabled, no real email destinations.')
