import json
DEFAULTS={"retrieval":{"min_score":0.08,"top_k":3,"min_coverage":0.5},"memory":{"default_scopes":["read:profile"]},"verifier":{"reject_causal_language":True}}
def validate_config(cfg):
    if not isinstance(cfg,dict): raise ValueError("config must be an object")
    for s in DEFAULTS:
        if s not in cfg: raise ValueError(f"missing config section: {s}")
    ms=cfg["retrieval"].get("min_score"); tk=cfg["retrieval"].get("top_k")
    if not isinstance(ms,(int,float)) or not 0<=ms<=1: raise ValueError("retrieval.min_score must be in [0,1]")
    if not isinstance(tk,int) or tk<1: raise ValueError("retrieval.top_k must be a positive integer")
    mc=cfg["retrieval"].get("min_coverage",0.5)
    if not isinstance(mc,(int,float)) or not 0<=mc<=1: raise ValueError("retrieval.min_coverage must be in [0,1]")
    if not isinstance(cfg["memory"].get("default_scopes"),list): raise ValueError("memory.default_scopes must be a list")
    if not isinstance(cfg["verifier"].get("reject_causal_language"),bool): raise ValueError("verifier.reject_causal_language must be boolean")
    return cfg
def load_config(path=None):
    if path is None: return validate_config(json.loads(json.dumps(DEFAULTS)))
    with open(path,encoding="utf-8") as f: return validate_config(json.load(f))
