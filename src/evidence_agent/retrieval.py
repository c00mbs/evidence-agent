import math, re
from dataclasses import dataclass
STOP={"the","a","an","is","are","was","were","what","which","who","when","where","how","did","does","do","of","in","on","for","to","and","or","with","by","at","from","it","its","this","that","be","as"}
def tokenize(text): return [t for t in re.findall(r"[a-z0-9]+",text.lower()) if t not in STOP and len(t)>1]
@dataclass
class EvidenceRecord:
    record_id:str; title:str; text:str; source:str="fictional-fixture"
    def __post_init__(self):
        if not self.record_id or not self.text: raise ValueError("record_id and text required")
class TfidfRetriever:
    """TF-IDF cosine retrieval implemented from scratch over in-memory evidence records."""
    def __init__(self,records=None):
        self.records=[]; self._idf={}; self._vectors=[]
        if records: self.index(records)
    def index(self,records):
        self.records=list(records)
        if len({r.record_id for r in self.records})!=len(self.records): raise ValueError("duplicate record_id")
        docs=[tokenize(r.title+" "+r.text) for r in self.records]; n=len(docs); df={}
        for d in docs:
            for t in set(d): df[t]=df.get(t,0)+1
        self._idf={t:math.log((1+n)/(1+c))+1 for t,c in df.items()}
        self._vectors=[self._vector(d) for d in docs]; return self
    def _vector(self,tokens):
        if not tokens: return {}
        tf={}
        for t in tokens: tf[t]=tf.get(t,0)+1
        vec={t:(c/len(tokens))*self._idf.get(t,math.log(2)+1) for t,c in tf.items()}
        norm=math.sqrt(sum(v*v for v in vec.values())) or 1.0
        return {t:v/norm for t,v in vec.items()}
    def search(self,query,top_k=3):
        if not self.records: return []
        q=self._vector(tokenize(query))
        scored=[]
        for rec,vec in zip(self.records,self._vectors):
            score=sum(q.get(t,0)*vec.get(t,0) for t in q)
            scored.append((round(score,6),rec))
        scored.sort(key=lambda x:(-x[0],x[1].record_id))
        return [(s,r) for s,r in scored[:top_k] if s>0]
