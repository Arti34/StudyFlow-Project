"""Optional genuine PyCaret AutoML experiment; never required for default app."""
import pandas as pd
from .mining import build_features,FEATURES

def pycaret_experiment(students,events):
    try:
        from pycaret.classification import setup,compare_models,pull
    except ImportError as exc:
        raise RuntimeError('PyCaret is not installed; use `pip install pycaret` in an isolated Python environment.') from exc
    df=build_features(students,events)[FEATURES+['at_risk']].copy()
    if df.at_risk.nunique()<2: raise ValueError('Need both classes for classification.')
    setup(data=df,target='at_risk',session_id=42,html=False,verbose=False,
          fold=3,train_size=.75)
    best=compare_models(sort='F1',n_select=1)
    return best,pull().copy()
