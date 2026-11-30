"""Model operations: simple population stability index and CPU latency benchmark."""
import time
import numpy as np
import pandas as pd

def psi(reference,latest,n_bins=7):
    """PSI is descriptive monitoring, not proof of model failure."""
    a=np.asarray(reference,dtype=float);b=np.asarray(latest,dtype=float)
    a=a[np.isfinite(a)];b=b[np.isfinite(b)]
    if len(a)<5 or len(b)<5:return float('nan')
    cuts=np.unique(np.quantile(a,np.linspace(0,1,n_bins+1)))
    if len(cuts)<3:return float('nan')
    cuts[0]=-np.inf;cuts[-1]=np.inf
    p,_=np.histogram(a,bins=cuts);q,_=np.histogram(b,bins=cuts)
    p=np.clip(p/max(p.sum(),1),1e-6,None)
    q=np.clip(q/max(q.sum(),1),1e-6,None)
    return float(np.sum((q-p)*np.log(q/p)))


def compare_early_late(events):
    weekly=events.groupby(['student_id','week'],as_index=False)['clicks'].sum()
    pivot=weekly.pivot(index='student_id',columns='week',values='clicks').fillna(0)
    cols=sorted(pivot.columns)
    if len(cols)<2:return float('nan')
    cut=len(cols)//2
    early=pivot[cols[:cut]].sum(axis=1)
    late=pivot[cols[cut:]].sum(axis=1)
    return psi(early,late)


def benchmark(recommender,student_id,goal='Python data mining',repeats=8):
    timings=[]
    for _ in range(repeats):
        t=time.perf_counter()
        recommender.recommend(goal,student_id,top_k=5)
        timings.append((time.perf_counter()-t)*1000)
    return pd.DataFrame([{'metric':'Inference latency, median (ms)','value':round(float(np.median(timings)),2)},
                         {'metric':'Inference latency, p95 (ms)','value':round(float(np.percentile(timings,95)),2)},
                         {'metric':'Number of items indexed','value':len(recommender.resources)}])
