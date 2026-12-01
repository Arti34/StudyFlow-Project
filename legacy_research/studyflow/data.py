"""Dataset adapters. No identity mapping between OULAD and course catalogs is assumed."""
from __future__ import annotations
from pathlib import Path
from dataclasses import dataclass
import numpy as np
import pandas as pd
from .demo import generate_demo, ROOT

@dataclass
class Bundle:
    students: pd.DataFrame
    events: pd.DataFrame
    resources: pd.DataFrame
    interactions: pd.DataFrame
    source: str
    notes: str


def load_demo() -> Bundle:
    folder = ROOT / 'data' / 'demo'
    if not (folder / 'students.csv').exists():
        generate_demo(folder)
    return Bundle(*(pd.read_csv(folder / x) for x in
                    ['students.csv','events.csv','resources.csv','interactions.csv']),
                  'SIMULATED DEMO', 'Synthetic outcomes and interactions. Do NOT claim real accuracy.')


def _find_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    norm = {str(col).lower().strip().replace('_',' ').replace(' ',''): col for col in df.columns}
    for option in candidates:
        matched = norm.get(option.lower().replace('_',' ').replace(' ',''))
        if matched is not None: return matched
    return None


def load_course_catalog(csv_file: str | Path) -> pd.DataFrame:
    """Import common Coursera Kaggle CSV schemas; no fake user-course join."""
    raw = pd.read_csv(csv_file)
    mapping = {
        'title':['course_name','Course Name','name','title'],
        'description':['Course Description','course_description','description','about'],
        'topics':['Skills','skills','course_skills','Gained Skills','topics'],
        'level':['Difficulty Level','course_difficulty','difficulty','level'],
        'url':['Course URL','course_url','url','link'],
        'popularity':['Course Rating','course_rating','rating'],
    }
    title = _find_column(raw, mapping['title'])
    if not title: raise ValueError('Course CSV needs a title column such as Course Name or course_name.')
    df = pd.DataFrame({'title':raw[title].fillna('').astype(str)})
    for target in ['description','topics','level','url','popularity']:
        match=_find_column(raw,mapping[target])
        df[target] = raw[match] if match else (0.5 if target=='popularity' else '')
    df=df[df['title'].str.strip().ne('')].drop_duplicates('title').reset_index(drop=True)
    df['resource_id']=[f'K{i+1:05d}' for i in range(len(df))]
    df['duration_minutes']=45
    df['popularity']=pd.to_numeric(df['popularity'],errors='coerce').fillna(0.5)
    rating_max=df['popularity'].max()
    if rating_max > 1.0: df['popularity']=df['popularity']/rating_max
    df['url']=df['url'].fillna('')
    return df[['resource_id','title','description','topics','level','duration_minutes','popularity','url']].fillna('')


def load_oulad(folder: str | Path, max_students: int = 800, days: int = 56) -> Bundle:
    """Load a bounded, leakage-aware cohort sample; process 400MB VLE in chunks.

    Define an enrolment as module+presentation+student (not student ID alone).
    Outcomes are targets only, never predictive inputs. Early activity uses days 0..days.
    """
    folder=Path(folder)
    for f in ['studentInfo.csv','studentVle.csv','vle.csv']:
        if not (folder/f).exists(): raise FileNotFoundError(f'Expected {folder/f}. Download OULAD first.')
    info=pd.read_csv(folder/'studentInfo.csv').drop_duplicates(['code_module','code_presentation','id_student'])
    info=info.sort_values(['code_module','code_presentation','id_student']).head(max_students).copy()
    for c in ('code_module','code_presentation','id_student'):
        info[c]=info[c].astype(str)
    keys=['code_module','code_presentation','id_student']
    info['student_id']=info[keys].agg('|'.join,axis=1)
    allowed=set(info['student_id'])
    vle=pd.read_csv(folder/'vle.csv',usecols=['code_module','code_presentation','id_site','activity_type'])
    for c in ('code_module','code_presentation','id_site'): vle[c]=vle[c].astype(str)
    relevant=[]
    for chunk in pd.read_csv(folder/'studentVle.csv', chunksize=200000,
                             usecols=['code_module','code_presentation','id_student','id_site','date','sum_click']):
        for c in ('code_module','code_presentation','id_student','id_site'): chunk[c]=chunk[c].astype(str)
        chunk=chunk[chunk['date'].between(0, days)].copy()
        chunk['student_id']=chunk[keys].agg('|'.join,axis=1)
        chunk=chunk[chunk['student_id'].isin(allowed)]
        if len(chunk): relevant.append(chunk)
    if not relevant: raise ValueError('No OULAD VLE activity in the selected time window.')
    clicks=pd.concat(relevant,ignore_index=True)
    clicks=clicks.merge(vle,on=['code_module','code_presentation','id_site'],how='left')
    clicks['activity_type']=clicks['activity_type'].fillna('unknown')
    clicks['week']=((clicks['date']//7)+1).astype(int)
    clicks['resource_id']='V'+clicks['code_module']+'_'+clicks['code_presentation']+'_'+clicks['id_site']
    event=clicks.groupby(['student_id','code_module','week','activity_type'],as_index=False)['sum_click'].sum()
    event=event.rename(columns={'code_module':'course_id','sum_click':'clicks'})
    agg=clicks.groupby('student_id').agg(total_clicks=('sum_click','sum'),active_days=('date','nunique'),activity_events=('date','size')).reset_index()
    students=info[['student_id','code_module','final_result']].rename(columns={'code_module':'course_id'}).merge(agg,on='student_id',how='left')
    students[['total_clicks','active_days','activity_events']]=students[['total_clicks','active_days','activity_events']].fillna(0)
    students['early_assessment_score']=np.nan
    if (folder/'studentAssessment.csv').exists() and (folder/'assessments.csv').exists():
        a=pd.read_csv(folder/'assessments.csv')
        sa=pd.read_csv(folder/'studentAssessment.csv')
        a=a[a['date'].fillna(1e9).between(0,days)]
        sa=sa.merge(a[['code_module','code_presentation','id_assessment']],on='id_assessment',how='inner')
        # Prevent look-ahead: the learner's submission date must also be inside
        # the observed early-term window, not merely the assignment due date.
        if 'date_submitted' not in sa.columns:
            raise ValueError('OULAD studentAssessment.csv lacks date_submitted; cannot prove cutoff safety.')
        sa=sa[sa['date_submitted'].between(0,days)].copy()
        for c in ('code_module','code_presentation','id_student'): sa[c]=sa[c].astype(str)
        sa['student_id']=sa[keys].agg('|'.join,axis=1)
        early=sa[sa['student_id'].isin(allowed)].groupby('student_id')['score'].mean()
        students['early_assessment_score']=students['student_id'].map(early)
    sites=clicks[['resource_id','activity_type','code_module','code_presentation','id_site']].drop_duplicates('resource_id').copy()
    sites['title']=sites['code_module']+' '+sites['activity_type']+' resource '+sites['id_site']
    sites['description']='OULAD virtual learning environment activity '+sites['activity_type']+' for module '+sites['code_module']
    sites['topics']=sites['code_module']+','+sites['activity_type']
    sites['level']='Not specified'; sites['duration_minutes']=45
    sites['popularity']=0.5; sites['url']=''
    resources=sites[['resource_id','title','description','topics','level','duration_minutes','popularity','url']]
    # One real historical user-item interaction per VLE site, with first/last activity day.
    interactions=clicks.groupby(['student_id','resource_id'],as_index=False).agg(rating=('sum_click','sum'),last_day=('date','max'))
    interactions['rating']=np.minimum(5,1+np.log1p(interactions['rating'])).round().astype(int)
    return Bundle(students,event,resources,interactions,'REAL OULAD',
                  f'OULAD enrolments sampled: {len(students)}. Activity days 0..{days}; VLE recommendation items are OULAD sites, not Coursera courses.')
