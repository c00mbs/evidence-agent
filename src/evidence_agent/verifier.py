import re
CAUSAL=[r"\bcaused\b",r"\bcauses\b",r"\bbecause of\b",r"\bled to\b",r"\bresulted in\b",r"\bdue to\b",r"\btherefore\b"]
class CitationVerifier:
    """Every claim sentence needs a citation; numbers must appear in cited evidence; causal language is rejected."""
    def __init__(self,reject_causal=True): self.reject_causal=reject_causal
    def verify(self,answer,evidence_by_id):
        errors=[]
        sentences=[s.strip() for s in re.split(r"(?<=[.!?])\s+",answer.strip()) if s.strip()]
        if not sentences: return {"ok":False,"errors":["empty answer"],"claims":0,"cited_claims":0}
        cited=0
        for sent in sentences:
            cites=re.findall(r"\[(E[0-9]+)\]",sent)
            if not cites: errors.append(f"uncited claim: {sent[:80]}")
            else: cited+=1
            for c in cites:
                if c not in evidence_by_id: errors.append(f"unknown citation {c}")
            numbers=re.findall(r"\b\d+(?:\.\d+)?%?\b",re.sub(r"\[E[0-9]+\]","",sent))
            cited_text=" ".join(evidence_by_id[c].text for c in cites if c in evidence_by_id)
            evidence_numbers=set(re.findall(r"\b\d+(?:\.\d+)?%?\b",cited_text))
            evidence_numbers |= {n.rstrip("%") for n in evidence_numbers}
            for num in numbers:
                if num.rstrip("%") not in evidence_numbers: errors.append(f"number {num} not in cited evidence")
            if self.reject_causal:
                for pat in CAUSAL:
                    if re.search(pat,sent.lower()): errors.append(f"causal language rejected: {sent[:80]}"); break
        return {"ok":not errors,"errors":errors,"claims":len(sentences),"cited_claims":cited}
