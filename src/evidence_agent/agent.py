import re
from dataclasses import dataclass, field
from .planner import Planner
from .retrieval import TfidfRetriever, tokenize
from .verifier import CitationVerifier
@dataclass
class AgentResult:
    status:str; answer:str; citations:list=field(default_factory=list); plan:list=field(default_factory=list); verification:dict=field(default_factory=dict)
class EvidenceAgent:
    """Extractive, deterministic agent: retrieve, cite, verify, or refuse. Optional model interface is pluggable and unused by default."""
    def __init__(self,records,min_score=0.08,top_k=3,trace=None,model=None,min_coverage=0.5):
        self.retriever=TfidfRetriever(records); self.min_score=min_score; self.top_k=top_k
        self.min_coverage=min_coverage; self.planner=Planner(); self.verifier=CitationVerifier(); self.trace=trace; self.model=model
        self._by_id={r.record_id:r for r in records}
    def answer(self,question):
        plan=self.planner.plan(question)
        hits=self.retriever.search(question,top_k=self.top_k)
        if self.trace: self.trace.record("retrieve",{"hits":[[s,r.record_id] for s,r in hits]})
        # Coverage gate: an entity match with the asked attribute absent (e.g. asking a
        # bakery record about stock price) must refuse, not answer a nearby sentence.
        coverage=0.0
        if hits:
            q=set(tokenize(question)); doc=set(tokenize(hits[0][1].title+" "+hits[0][1].text))
            coverage=len(q & doc)/len(q) if q else 0.0
        if self.trace: self.trace.record("coverage",{"coverage":round(coverage,4),"min_coverage":self.min_coverage})
        if not hits or hits[0][0]<self.min_score or coverage<self.min_coverage:
            if self.trace: self.trace.record("refuse",{"reason":"insufficient evidence"})
            return AgentResult("refused","I cannot answer from the available evidence.",[],plan,{"ok":True,"errors":[],"claims":0,"cited_claims":0})
        # Extractive answer: best-matching sentence from the top record, cited. Deterministic; no generation.
        score,rec=hits[0]; q=set(tokenize(question))
        sentences=[s.strip() for s in re.split(r"(?<=[.!?])\s+",rec.text) if s.strip()]
        best=max(sentences,key=lambda s:(len(q & set(tokenize(s))),-len(s))) if sentences else rec.text
        # Strip causal connectives by refusing to emit a causal sentence as-is: pick next best non-causal sentence.
        causal=re.compile(r"\b(caused|causes|because of|led to|resulted in|due to|therefore)\b",re.I)
        if causal.search(best):
            alternatives=[s for s in sentences if not causal.search(s)]
            if not alternatives:
                return AgentResult("refused","I cannot answer from the available evidence without unsupported causal language.",[],plan,{"ok":True,"errors":[],"claims":0,"cited_claims":0})
            best=max(alternatives,key=lambda s:(len(q & set(tokenize(s))),-len(s)))
        answer=f"{best.rstrip('.')} [{rec.record_id}]."
        verification=self.verifier.verify(answer,self._by_id)
        if self.trace: self.trace.record("verify",{"ok":verification["ok"],"errors":verification["errors"]})
        if not verification["ok"]:
            return AgentResult("refused","I cannot answer from the available evidence with verified citations.",[],plan,verification)
        return AgentResult("answered",answer,[rec.record_id],plan,verification)
