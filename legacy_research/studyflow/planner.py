"""Deterministic explainable scheduling rules, not claimed ML optimization."""
from datetime import date
import pandas as pd

def prioritize(tasks:pd.DataFrame,available_hours:float=3.0,today=None)->pd.DataFrame:
    today=today or date.today()
    result=tasks.copy()
    if result.empty:return result
    required={'task','due_date','hours','importance'}
    if not required.issubset(result.columns):raise ValueError(f'Tasks require {required}')
    result['due_date']=pd.to_datetime(result.due_date,errors='coerce').dt.date
    result=result.dropna(subset=['due_date'])
    if result.empty:return result
    result['days_left']=(pd.to_datetime(result.due_date)-pd.Timestamp(today)).dt.days
    result['hours']=pd.to_numeric(result.hours,errors='coerce').fillna(1).clip(lower=.25)
    result['importance']=pd.to_numeric(result.importance,errors='coerce').fillna(3).clip(1,5)
    result['priority_score']=((result.importance*2.0)+(10/(result.days_left.clip(lower=0)+1))
                              +(result.days_left.lt(0).astype(float)*5))
    result=result.sort_values(['priority_score','due_date'],ascending=[False,True])
    budget=max(0,float(available_hours));allocation=[]
    for hours in result.hours:
        a=min(hours,budget)
        allocation.append(round(a,2));budget-=a
    result['hours_suggested_today']=allocation
    result['reason']=result.apply(lambda r:('overdue; ' if r.days_left<0 else f'due in {r.days_left} days; ')
                         +f'importance {int(r.importance)}/5',axis=1)
    return result.reset_index(drop=True)
