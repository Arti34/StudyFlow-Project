"""Shared evidence-based learning profile. No inferred grades from missing values.

Used by My Subjects and the next-best-action service. Academic OULAD models are
separate experiments until their inference features match StudyFlow observations.
"""
from datetime import date, timedelta
from .db import row, rows
from .dashboard_service import local_dates, time_totals


def topic_assessment_stats(c, owner_id, subject_id=None):
    """Graded answers only; missing/ungraded answers are not incorrect."""
    parameters=[owner_id]
    subject_predicate=''
    if subject_id:
        subject_predicate=' AND q.subject_id=?'
        parameters.append(subject_id)
    return rows(c,'''SELECT q.topic_id,q.subject_id,COUNT(a.correct) assessed_answers,
         SUM(CASE WHEN a.correct=1 THEN 1 ELSE 0 END) correct,
         SUM(CASE WHEN a.correct=0 THEN 1 ELSE 0 END) incorrect
        FROM quiz_answers a JOIN questions q ON q.id=a.question_id
        JOIN quiz_attempts qa ON qa.id=a.attempt_id AND qa.owner_id=a.owner_id
        JOIN topics t ON t.id=q.topic_id AND t.owner_id=q.owner_id AND t.archived_at IS NULL
        WHERE a.owner_id=? AND qa.status IN ('submitted','review_needed')
           AND a.correct IS NOT NULL '''+subject_predicate+'''
        GROUP BY q.topic_id,q.subject_id''',parameters)


def profile_for(c,user,subject_id=None):
    """Read-only, per-owner profile with explicit evidence and no fake probabilities."""
    params=[user['id']]+([subject_id] if subject_id else [])
    wh=' AND subject_id=?' if subject_id else ''
    topics=rows(c,'SELECT id,subject_id,name,sort_order FROM topics WHERE owner_id=? AND archived_at IS NULL'+wh+' ORDER BY subject_id,sort_order,name',params)
    assessed={(x['subject_id'],x['topic_id']):x for x in topic_assessment_stats(c,user['id'],subject_id)}
    topic_profiles=[]
    for t in topics:
        stat=assessed.get((t['subject_id'],t['id']))
        answered=stat['assessed_answers'] if stat else 0
        correct=stat['correct'] if stat else 0
        pct=round(100*correct/answered) if answered else None
        # A single correct attempt cannot establish topic mastery.
        if not answered:label='not_assessed'
        elif answered>=6 and pct>=80:label='strong'
        elif pct<60:label='needs_practice'
        else:label='developing'
        topic_profiles.append({**t,'assessed_answers':answered,'correct_answers':correct,
            'incorrect_answers':(answered-correct),'accuracy_pct':pct,'proficiency':label,
            'evidence':'quiz_answers' if answered else 'no_grading_evidence'})
    quiz_stats=row(c,'''SELECT COUNT(*) attempts,AVG(score) avg_score FROM quiz_attempts
      WHERE owner_id=? AND status='submitted' AND score IS NOT NULL'''+wh,params)
    task_stats=row(c,'''SELECT COUNT(*) total,
      SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) completed,
      SUM(CASE WHEN status!='completed' AND due_date IS NOT NULL AND due_date<? THEN 1 ELSE 0 END) overdue
      FROM tasks WHERE owner_id=?'''+wh,[local_dates(user)[0].isoformat(),user['id']]+([subject_id] if subject_id else []))
    all_time,sub_time=time_totals(c,user,subject_id)
    today=local_dates(user)[0]
    last_28=[(today-timedelta(days=i)).isoformat() for i in range(28)]
    minutes=round(sum(sub_time.get(d,0) for d in last_28))
    active_days=sum(sub_time.get(d,0)>0 for d in last_28)
    mistakes=sum(x['incorrect_answers'] for x in topic_profiles)
    observed=sum(x['assessed_answers'] for x in topic_profiles)
    overdue=int(task_stats['overdue'] or 0)
    # No statistical-risk language: deterministic, transparent priority signal.
    if observed<3 and not overdue:
        risk='insufficient_data';reasons=['Not enough graded topic answers or overdue deadlines to assess risk.']
    else:
        reasons=[]
        if observed>=3 and mistakes/observed>=.4:reasons.append('40% or more of assessed topic answers were incorrect.')
        if overdue:reasons.append(f'{overdue} assignment or study task(s) are overdue.')
        risk='elevated_attention' if len(reasons)>=2 or overdue>=2 else 'attention' if reasons else 'no_current_flags'
        if not reasons:reasons=['No elevated risk flags from recorded grades and deadlines.']
    feedback=row(c,'''SELECT COUNT(*) interactions FROM interactions WHERE owner_id=?''',(user['id'],))
    return {'subject_id':subject_id or 'all','method':'deterministic_learning_profile_v1',
      'source':'saved_studyflow_activity','academic_risk':{'label':risk,'method':'rule_based_not_model_probability','reasons':reasons},
      'quiz':{'graded_quiz_attempts':quiz_stats['attempts'] or 0,'average_score_pct':round(quiz_stats['avg_score'],1) if quiz_stats['avg_score'] is not None else None,
          'graded_topic_answers':observed,'incorrect_topic_answers':mistakes},
      'study':{'last_28_days_minutes':minutes,'days_with_study_in_last_28':active_days},
      'tasks':{'total':task_stats['total'] or 0,'completed':task_stats['completed'] or 0,'overdue':overdue},
      'feedback':{'resource_interactions':feedback['interactions'] or 0},
      'topics':topic_profiles,
      'limitations':['This is a rule-based student profile, not an OULAD-trained probability.','Missing quiz results are not treated as low scores.']}
