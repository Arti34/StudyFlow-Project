"""Content, collaborative, association and hybrid ranking; honest holdout evaluation."""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .mining import association_rules


def _unit(x):
    x=np.asarray(x,dtype=float)
    if x.size==0:return x
    vmin,vmax=np.nanmin(x),np.nanmax(x)
    return (x-vmin)/(vmax-vmin) if vmax-vmin>1e-9 else np.zeros_like(x)

class Recommender:
    def __init__(self,resources:pd.DataFrame,interactions:pd.DataFrame,seed=42):
        self.resources=resources.drop_duplicates('resource_id').copy().reset_index(drop=True)
        self.resources['resource_id']=self.resources['resource_id'].astype(str)
        self.interactions=interactions.copy()
        self.interactions['resource_id']=self.interactions['resource_id'].astype(str)
        self.interactions['student_id']=self.interactions['student_id'].astype(str)
        self.interactions=self.interactions[self.interactions.resource_id.isin(self.resources.resource_id)]
        self.ids=self.resources.resource_id.tolist()
        self.iidx={rid:i for i,rid in enumerate(self.ids)}
        contents=self.resources[['title','description','topics','level']].fillna('').astype(str).agg(' '.join,axis=1).tolist()
        self.vectorizer=TfidfVectorizer(stop_words='english',ngram_range=(1,2),max_features=14000,sublinear_tf=True)
        self.doc_vectors=self.vectorizer.fit_transform(contents)
        self.popularity=_unit(self.resources['popularity'].apply(pd.to_numeric,errors='coerce').fillna(.5).to_numpy())
        self.user_resources={uid:set(g.resource_id.astype(str)) for uid,g in self.interactions.groupby('student_id')}
        self.user_map={uid:i for i,uid in enumerate(sorted(self.user_resources))}
        self.collab=None
        self.svd=None
        # Collaborative filtering on one unified USER-ITEM domain, NOT a cross-dataset ID join.
        if len(self.user_map)>=3 and len(self.ids)>=4 and len(self.interactions)>=12:
            tmp=self.interactions.groupby(['student_id','resource_id'],as_index=False)['rating'].max()
            rows=tmp.student_id.map(self.user_map).to_numpy(dtype=int)
            cols=tmp.resource_id.map(self.iidx).to_numpy(dtype=int)
            vals=pd.to_numeric(tmp.rating,errors='coerce').fillna(1).clip(lower=1).to_numpy(dtype=float)
            matrix=csr_matrix((vals,(rows,cols)),shape=(len(self.user_map),len(self.ids)))
            n_comp=min(12,len(self.user_map)-1,len(self.ids)-1)
            if n_comp>=2:
                self.svd=TruncatedSVD(n_components=n_comp,random_state=seed)
                transformed=self.svd.fit_transform(matrix)
                self.collab=transformed @ self.svd.components_
        self.association=self._association_scores()

    def _association_scores(self):
        # Bound candidate space to 60 popular items. Interactions are grouped by student.
        popular=set(self.interactions.resource_id.value_counts().head(60).index)
        baskets=[set(g.resource_id) & popular for _,g in self.interactions.groupby('student_id')]
        rules=association_rules(baskets,min_support=.035,min_confidence=.20,max_size=2,limit_items=60)
        assoc={}
        for row in rules.itertuples(index=False):
            if ',' in row.antecedent or ',' in row.consequent:continue
            if row.lift<=1:continue
            assoc.setdefault(row.antecedent,[]).append((row.consequent,row.confidence*min(row.lift,3)))
        return assoc

    def recommend(self,goal:str,student_id:str|None=None,method:str='hybrid',top_k:int=5,
                  hide_seen:bool=True,feedback:dict|None=None):
        if method not in ('hybrid','content','collaborative','association','popularity','hybrid_no_content','hybrid_no_collaborative'):
            raise ValueError('Unknown ranking method')
        query=(goal or '').strip()
        try:
            q=self.vectorizer.transform([query])
            content=cosine_similarity(q,self.doc_vectors).ravel() if query else np.zeros(len(self.ids))
        except ValueError:
            content=np.zeros(len(self.ids))
        content=_unit(content)
        collab=np.zeros(len(self.ids))
        if student_id in self.user_map and self.collab is not None:
            collab=_unit(self.collab[self.user_map[student_id]])
        association=np.zeros(len(self.ids))
        for prior in self.user_resources.get(student_id,set()):
            for rid,weight in self.association.get(prior,[]):
                if rid in self.iidx:association[self.iidx[rid]]+=weight
        association=_unit(association)
        pop=self.popularity.copy()
        # Weights reallocate gracefully for anonymous or new students.
        available={'content':content,'collaborative':collab,'association':association,'popularity':pop}
        if method in ('hybrid','hybrid_no_content','hybrid_no_collaborative'):
            weights={'content':.50,'collaborative':.28,'association':.12,'popularity':.10}
            if method=='hybrid_no_content':weights={'content':0,'collaborative':.68,'association':.20,'popularity':.12}
            if method=='hybrid_no_collaborative':weights={'content':.75,'collaborative':0,'association':.13,'popularity':.12}
            if student_id not in self.user_map or self.collab is None:
                weights={'content':.82,'collaborative':0,'association':0,'popularity':.18} if method!='hybrid_no_content' else {'content':0,'collaborative':0,'association':.20,'popularity':.80}
            scores=sum(weights[k]*available[k] for k in weights)
        else: scores=(pop.copy() if method in ('collaborative','association') and not np.any(available[method]) else available[method].copy())
        df=self.resources.copy()
        df['score']=scores
        df['content_score']=content
        df['collab_score']=collab
        df['association_score']=association
        df['popularity_score']=pop
        seen=self.user_resources.get(student_id,set())
        if hide_seen:df=df[~df.resource_id.isin(seen)]
        if feedback:
            df=df[~df.resource_id.isin({k for k,v in feedback.items() if v<0})].copy()
            df['score']=df['score']+df.resource_id.map(lambda rid:.15 if feedback.get(rid,0)>0 else 0)
        df=df.sort_values(['score','title'],ascending=[False,True]).head(top_k).copy()
        def explain(row):
            facts=[]
            if row['content_score']>=.25:facts.append('matches your learning goal')
            if row['collab_score']>=.6 and student_id in self.user_map:facts.append('similar historical interaction patterns')
            if row['association_score']>=.3:facts.append('frequently accessed with your resources')
            if not facts:facts=['available learning resource / popularity baseline']
            return '; '.join(facts)
        df['reason']=df.apply(explain,axis=1)
        return df.reset_index(drop=True)


def evaluate_ranking(resources:pd.DataFrame,interactions:pd.DataFrame,goal_by_student:dict|None=None,
                     top_k:int=5,n_users:int=35,seed:int=42) -> pd.DataFrame:
    """Per-user leave-one-out holdout. All candidate models fitted on training only.
    Not a chronological test unless the optional last_day field is available.
    Binary relevance = a held-out positive interaction, NOT course satisfaction.
    """
    rng=np.random.default_rng(seed)
    users=[u for u,g in interactions.groupby('student_id') if g.resource_id.nunique()>=3]
    if not users:return pd.DataFrame()
    chosen=rng.choice(users,size=min(len(users),n_users),replace=False)
    train=interactions.copy()
    held={}
    for uid in chosen:
        g=train[train.student_id==uid]
        positives=g[pd.to_numeric(g.rating,errors='coerce').fillna(0)>=3]
        if positives.empty:positives=g
        if 'last_day' in positives:
            drop_index=positives.sort_values('last_day').index[-1]
        else:drop_index=int(rng.choice(positives.index))
        held[uid]=str(train.loc[drop_index,'resource_id'])
        train=train.drop(index=drop_index)
    model=Recommender(resources,train,seed=seed)
    rows=[]
    for algo in ['popularity','content','collaborative','hybrid','hybrid_no_content','hybrid_no_collaborative']:
        hits=[];ndcgs=[]
        for uid,wanted in held.items():
            goal=(goal_by_student or {}).get(uid,'')
            rec=model.recommend(goal,uid,method=algo,top_k=top_k,hide_seen=True)
            ids=rec.resource_id.tolist()
            hit=int(wanted in ids)
            hits.append(hit)
            ndcgs.append(float(1/np.log2(ids.index(wanted)+2)) if hit else 0.)
        rows.append({'algorithm':algo,'users_evaluated':len(held),f'Precision@{top_k}':round(float(np.mean(hits)/top_k),3),f'HitRate@{top_k}':round(float(np.mean(hits)),3),
                    f'Recall@{top_k}':round(float(np.mean(hits)),3),f'NDCG@{top_k}':round(float(np.mean(ndcgs)),3)})
    return pd.DataFrame(rows)
