import sys, unittest; sys.path.insert(0,"src")
from evidence_agent import ToolRegistry, ConsentMemory, PermissionError_
class T(unittest.TestCase):
 def test_tool_scope_and_schema(self):
  t=ToolRegistry(); t.register("add",lambda a,b:a+b,{"a":{"type":"number","required":True},"b":{"type":"number","required":True}},["tool:calc"])
  self.assertEqual(t.call("add",{"a":2,"b":3},["tool:calc"]),5)
  with self.assertRaises(PermissionError_): t.call("add",{"a":2,"b":3},[])
  with self.assertRaises(Exception): t.call("add",{"a":"x","b":3},["tool:calc"])
  self.assertEqual(t.blocked,1)
 def test_memory_consent_and_revocation(self):
  m=ConsentMemory(); m.write("name","Fictional Person","read:profile",["read:profile"])
  self.assertEqual(m.read("name",["read:profile"]),"Fictional Person")
  with self.assertRaises(PermissionError_): m.read("name",[])
  m.revoke("read:profile")
  with self.assertRaises(PermissionError_): m.write("name","x","read:profile",["read:profile"])
  self.assertEqual(m.keys(["read:profile"]),[])
if __name__=="__main__": unittest.main()
