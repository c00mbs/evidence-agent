import sys, unittest; sys.path.insert(0,"src")
from evidence_agent import EvidenceAgent, EvidenceRecord, CitationVerifier, TraceLog, load_config, validate_config
RECS=[EvidenceRecord("E1","Harbor","The fictional harbor counted 42 boats in June. The harbor opened in 1998."),
      EvidenceRecord("E2","Library","The fictional library lent 17 books in June.")]
class T(unittest.TestCase):
 def test_answer_cited_and_refusal(self):
  a=EvidenceAgent(RECS)
  r=a.answer("How many boats did the fictional harbor count in June?")
  self.assertEqual(r.status,"answered"); self.assertIn("[E1]",r.answer); self.assertIn("42",r.answer)
  r2=a.answer("What is the capital city of the fictional moon colony Zorath?")
  self.assertEqual(r2.status,"refused")
 def test_verifier_rejects_uncited_number_and_causal(self):
  v=CitationVerifier(); by={r.record_id:r for r in RECS}
  self.assertFalse(v.verify("The harbor counted 42 boats.",by)["ok"])
  self.assertFalse(v.verify("The harbor counted 99 boats [E1].",by)["ok"])
  self.assertFalse(v.verify("Rain caused the harbor count [E1].",by)["ok"])
  self.assertTrue(v.verify("The fictional harbor counted 42 boats in June [E1].",by)["ok"])
 def test_trace_chain_and_config(self):
  t=TraceLog(); t.record("a",{"x":1}); t.record("b",{}); self.assertTrue(t.verify())
  self.assertIn("retrieval",load_config("config.example.json"))
  with self.assertRaises(ValueError): validate_config({"retrieval":{"min_score":2,"top_k":3},"memory":{"default_scopes":[]},"verifier":{"reject_causal_language":True}})
if __name__=="__main__": unittest.main()
