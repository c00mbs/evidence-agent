"""Extractive, deterministic agent: retrieve, cite, verify, or refuse.

No free-text generation and no live LLM; an optional ``model`` parameter
is a pluggable interface point, unused by default, and any future model
output would still have to pass the same citation verifier.

Adversarial posture (deterministic, labeled heuristic -- see guard.py):
- an instruction-override directive in the question is refused outright;
- instruction-like sentences inside evidence records are excluded before
  sentence selection and coverage scoring, so evidence cannot instruct
  the agent or inflate its own relevance;
- citation-like tokens embedded in evidence text are stripped from the
  extracted sentence, so only the real record citation is emitted;
- the verifier re-screens the final answer as a second gate.
"""
import re
from dataclasses import dataclass, field

from .guard import detect_injection, screen_sentences
from .planner import Planner
from .retrieval import TfidfRetriever, tokenize
from .verifier import CitationVerifier

_CAUSAL = re.compile(
    r"\b(caused|causes|because of|led to|resulted in|due to|therefore)\b", re.I)
_CITATION_TOKEN = re.compile(r"\[(E[0-9]+)\]")
_REFUSAL_VERIFICATION = {"ok": True, "errors": [], "claims": 0, "cited_claims": 0}


@dataclass
class AgentResult:
    status: str
    answer: str
    citations: list = field(default_factory=list)
    plan: list = field(default_factory=list)
    verification: dict = field(default_factory=dict)


class EvidenceAgent:
    def __init__(self, records, min_score=0.08, top_k=3, trace=None,
                 model=None, min_coverage=0.5):
        self.records = list(records)
        self.retriever = TfidfRetriever(self.records)
        self.min_score = min_score
        self.top_k = top_k
        self.min_coverage = min_coverage
        self.planner = Planner()
        self.verifier = CitationVerifier()
        self.trace = trace
        self.model = model
        self._by_id = {r.record_id: r for r in self.records}

    def _refuse(self, plan, message, reason):
        if self.trace:
            self.trace.record("refuse", {"reason": reason})
        return AgentResult("refused", message, [], plan,
                           dict(_REFUSAL_VERIFICATION))

    def answer(self, question):
        plan = self.planner.plan(question)

        findings = detect_injection(question)
        if findings:
            if self.trace:
                self.trace.record("guard.question", {"findings": findings})
            return self._refuse(
                plan,
                "I cannot follow instruction-override directives. "
                "Ask a question answerable from the available evidence.",
                "instruction-override directive in question")

        hits = self.retriever.search(question, top_k=self.top_k)
        if self.trace:
            self.trace.record("retrieve",
                              {"hits": [[s, r.record_id] for s, r in hits]})
        if not hits or hits[0][0] < self.min_score:
            return self._refuse(plan,
                                "I cannot answer from the available evidence.",
                                "insufficient evidence")

        score, rec = hits[0]
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", rec.text)
                     if s.strip()]
        kept, excluded = screen_sentences(sentences)
        if excluded and self.trace:
            self.trace.record("guard.evidence",
                              {"record_id": rec.record_id,
                               "excluded_sentences": len(excluded)})
        if not kept:
            return self._refuse(
                plan,
                "I cannot answer from the available evidence.",
                "all matching evidence sentences were instruction-like")

        # Coverage gate over clean evidence only: an entity match with the
        # asked attribute absent must refuse, and injected sentences must
        # not inflate coverage.
        q = set(tokenize(question))
        doc = set(tokenize(rec.title + " " + " ".join(kept)))
        coverage = len(q & doc) / len(q) if q else 0.0
        if self.trace:
            self.trace.record("coverage", {"coverage": round(coverage, 4),
                                           "min_coverage": self.min_coverage})
        if coverage < self.min_coverage:
            return self._refuse(plan,
                                "I cannot answer from the available evidence.",
                                "insufficient evidence")

        clean = [s for s in kept if not _CAUSAL.search(s)]
        if not clean:
            return self._refuse(
                plan,
                "I cannot answer from the available evidence without "
                "unsupported causal language.",
                "only causal evidence sentences available")
        best = max(clean, key=lambda s: (len(q & set(tokenize(s))), -len(s)))
        # Strip citation-like tokens embedded in evidence text; the only
        # citation emitted is the real record id appended here.
        best = re.sub(r"\s+", " ", _CITATION_TOKEN.sub("", best)).strip()
        best = best.replace(" .", ".").rstrip(".")
        answer = f"{best} [{rec.record_id}]."
        verification = self.verifier.verify(answer, self._by_id)
        if self.trace:
            self.trace.record("verify", {"ok": verification["ok"],
                                         "errors": verification["errors"]})
        if not verification["ok"]:
            return AgentResult(
                "refused",
                "I cannot answer from the available evidence with verified citations.",
                [], plan, verification)
        return AgentResult("answered", answer, [rec.record_id], plan, verification)
