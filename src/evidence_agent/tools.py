class PermissionError_(Exception): pass
class ToolError(Exception): pass
TYPES={"string":str,"number":(int,float),"integer":int,"boolean":bool,"array":list,"object":dict}
class ToolRegistry:
    """Typed tool schemas with permission scopes. A tool runs only if the caller holds every required scope."""
    def __init__(self,trace=None): self._tools={}; self.trace=trace; self.blocked=0; self.executed=0
    def register(self,name,fn,schema,required_scopes):
        if name in self._tools: raise ValueError(f"duplicate tool {name}")
        if not callable(fn): raise ValueError("fn must be callable")
        for field,spec in schema.items():
            if spec.get("type") not in TYPES: raise ValueError(f"unknown type for {field}")
        self._tools[name]={"fn":fn,"schema":schema,"scopes":set(required_scopes)}; return name
    def _validate(self,name,args):
        schema=self._tools[name]["schema"]
        if not isinstance(args,dict): raise ToolError("args must be an object")
        for field,spec in schema.items():
            if spec.get("required") and field not in args: raise ToolError(f"missing required arg {field}")
            if field in args:
                expected=TYPES[spec["type"]]
                if spec["type"]=="integer" and isinstance(args[field],bool): raise ToolError(f"{field} must be integer")
                if spec["type"]=="number" and isinstance(args[field],bool): raise ToolError(f"{field} must be number")
                if not isinstance(args[field],expected): raise ToolError(f"{field} must be {spec['type']}")
        extra=set(args)-set(schema)
        if extra: raise ToolError(f"unknown args: {sorted(extra)}")
    def call(self,name,args,granted_scopes):
        if name not in self._tools: raise ToolError(f"unknown tool {name}")
        missing=self._tools[name]["scopes"]-set(granted_scopes or [])
        if missing:
            self.blocked+=1
            if self.trace: self.trace.record("tool.blocked",{"tool":name,"missing_scopes":sorted(missing)})
            raise PermissionError_(f"missing scopes: {sorted(missing)}")
        self._validate(name,args)
        result=self._tools[name]["fn"](**args); self.executed+=1
        if self.trace: self.trace.record("tool.call",{"tool":name,"args":sorted(args)})
        return result
    def list_tools(self): return sorted(self._tools)
