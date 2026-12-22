import sys, unittest; sys.path.insert(0,"src")
from evidence_agent import EvidenceRecord, TfidfRetriever, Planner
RECS=[EvidenceRecord("E1","Harbor","The fictional harbor counted 42 boats in June."),
      EvidenceRecord("E2","Library","The fictional library lent 17 books in June."),
      EvidenceRecord("E3","Garden","The fictional garden planted 9 rows of beans.")]
class T(unittest.TestCase):
 def test_tfidf_ranks_relevant_first(self):
  hits=TfidfRetriever(RECS).search("harbor boats June")
  self.assertEqual(hits[0][1].record_id,"E1"); self.assertGreater(hits[0][0],0)
 def test_planner_compare_and_count(self):
  steps=[s["action"] for s in Planner().plan("Compare and count the totals")]
  self.assertIn("retrieve evidence",steps); self.assertTrue(any("cited numbers" in s for s in steps))
 def test_planner_rejects_empty(self):
  with self.assertRaises(ValueError): Planner().plan("  ")
if __name__=="__main__": unittest.main()
