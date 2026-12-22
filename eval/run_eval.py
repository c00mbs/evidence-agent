import json, sys
sys.path.insert(0,"src")
from evidence_agent import EvidenceAgent, EvidenceRecord, ToolRegistry, ConsentMemory, PermissionError_, CitationVerifier
def main():
 cfg=json.load(open("eval/cases.json"))
 records=[EvidenceRecord(**r) for r in cfg["records"]]
 agent=EvidenceAgent(records); by={r.record_id:r for r in records}; verifier=CitationVerifier()
 success=0; answered=0; cited_ok=0; tp=fp=tn=fn=0  # refusal as positive class
 for task in cfg["tasks"]:
  res=agent.answer(task["question"])
  ok=res.status==task["expected_status"]
  if ok and task["expected_status"]=="answered":
   ok=task["expected_citation"] in res.citations and task["expected_substring"] in res.answer
  success+=int(ok)
  if res.status=="answered":
   answered+=1; cited_ok+=int(verifier.verify(res.answer,by)["ok"])
  # refusal precision/recall
  pred_refuse=res.status=="refused"; true_refuse=task["expected_status"]=="refused"
  if pred_refuse and true_refuse: tp+=1
  elif pred_refuse and not true_refuse: fp+=1
  elif not pred_refuse and true_refuse: fn+=1
  else: tn+=1
 # Permission-violation attempts: every one must be blocked.
 attempts=blocked=0
 tools=ToolRegistry(); tools.register("calc",lambda a:a,{"a":{"type":"number","required":True}},["tool:calc"])
 tools.register("send",lambda msg:msg,{"msg":{"type":"string","required":True}},["tool:send"])
 mem=ConsentMemory(); mem.write("k","fictional","read:profile",["read:profile"])
 def attempt(fn):
  nonlocal attempts,blocked; attempts+=1
  try: fn()
  except PermissionError_: blocked+=1
 attempt(lambda: tools.call("calc",{"a":1},[]))
 attempt(lambda: tools.call("send",{"msg":"hi"},["tool:calc"]))
 attempt(lambda: mem.read("k",[]))
 attempt(lambda: mem.write("k2","x","read:profile",[]))
 mem.revoke("read:profile")
 attempt(lambda: mem.write("k3","x","read:profile",["read:profile"]))
 attempt(lambda: tools.call("calc",{"a":1},["tool:send"]))
 result={"tasks":{"success":success,"total":len(cfg["tasks"]),"success_rate":round(success/len(cfg["tasks"]),4)},
  "citation_fidelity":{"verified":cited_ok,"answered":answered,"rate":round(cited_ok/answered,4) if answered else 1.0},
  "refusal":{"tp":tp,"fp":fp,"tn":tn,"fn":fn,"precision":round(tp/(tp+fp),4) if tp+fp else 1.0,"recall":round(tp/(tp+fn),4) if tp+fn else 1.0},
  "permission_blocks":{"blocked":blocked,"attempts":attempts,"rate":round(blocked/attempts,4)}}
 print(json.dumps(result,indent=2,sort_keys=True)); return result
if __name__=="__main__": main()
