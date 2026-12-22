import hashlib, json, time
class TraceLog:
    """Append-only trace with SHA-256 hash chain; records decisions, not private content by default."""
    def __init__(self): self._events=[]
    def record(self,kind,detail=None,timestamp=None):
        if not kind: raise ValueError("kind required")
        prev=self._events[-1]["hash"] if self._events else "0"*64
        e={"seq":len(self._events)+1,"timestamp":timestamp if timestamp is not None else time.time(),"kind":kind,"detail":detail or {},"prev_hash":prev}
        e["hash"]=hashlib.sha256(json.dumps(e,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        self._events.append(e); return dict(e)
    def events(self): return [dict(e) for e in self._events]
    def verify(self):
        prev="0"*64
        for e in self._events:
            if e["prev_hash"]!=prev: return False
            body={k:v for k,v in e.items() if k!="hash"}
            if hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()!=e["hash"]: return False
            prev=e["hash"]
        return True
