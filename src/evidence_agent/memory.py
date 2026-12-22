from .tools import PermissionError_
class ConsentMemory:
    """Consent-scoped memory: each entry needs a scope; reads/writes check granted scopes; revocation deletes and blocks."""
    def __init__(self,trace=None): self._entries={}; self._revoked=set(); self.trace=trace; self.blocked=0
    def grant(self,scope): self._revoked.discard(scope)
    def revoke(self,scope):
        self._revoked.add(scope)
        removed=[k for k,(s,v) in self._entries.items() if s==scope]
        for k in removed: del self._entries[k]
        if self.trace: self.trace.record("memory.revoke",{"scope":scope,"removed":len(removed)})
        return len(removed)
    def _check(self,scope,granted,action):
        if scope in self._revoked or scope not in set(granted or []):
            self.blocked+=1
            if self.trace: self.trace.record("memory.blocked",{"scope":scope,"action":action})
            raise PermissionError_(f"{action} denied for scope {scope}")
    def write(self,key,value,scope,granted_scopes):
        self._check(scope,granted_scopes,"write"); self._entries[key]=(scope,value)
        if self.trace: self.trace.record("memory.write",{"key":key,"scope":scope})
        return key
    def read(self,key,granted_scopes):
        if key not in self._entries: return None
        scope,value=self._entries[key]; self._check(scope,granted_scopes,"read"); return value
    def keys(self,granted_scopes):
        return sorted(k for k,(s,v) in self._entries.items() if s in set(granted_scopes or []) and s not in self._revoked)
