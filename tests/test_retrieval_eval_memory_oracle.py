import unittest

from evidence_agent import ConsentMemory, EvidenceRecord, TfidfRetriever
from evidence_agent.memory_oracle import (MemoryOracle, audit_memory,
                                          check_sequence,
                                          poisoning_scenarios)
from evidence_agent.retrieval_eval import (RelevanceTriple,
                                           evaluate_retrieval,
                                           evaluate_triples, hard_negatives,
                                           ranking_metrics)


def fixture_retriever():
    return TfidfRetriever([
        EvidenceRecord("r1", "Solar grant",
                       "solar panels grant funding for schools"),
        EvidenceRecord("r2", "Roads", "highway road repair budget"),
        EvidenceRecord("r3", "Solar jobs",
                       "solar installation jobs training"),
    ])


class RankingMetricsTests(unittest.TestCase):
    def test_perfect_ranking(self):
        m = ranking_metrics(["r1", "r3", "r2"], {"r1"}, ks=(1, 3))
        self.assertEqual(m["recall@1"], 1.0)
        self.assertEqual(m["ndcg@3"], 1.0)
        self.assertEqual(m["mrr"], 1.0)

    def test_relevant_second(self):
        m = ranking_metrics(["r3", "r1"], {"r1"}, ks=(1, 2))
        self.assertEqual(m["recall@1"], 0.0)
        self.assertEqual(m["recall@2"], 1.0)
        self.assertEqual(m["mrr"], 0.5)
        self.assertLess(m["ndcg@2"], 1.0)

    def test_empty_relevant_rejected(self):
        with self.assertRaises(ValueError):
            ranking_metrics(["r1"], set())


class RetrievalEvalTests(unittest.TestCase):
    def test_evaluate_retrieval_macro_and_rows(self):
        report = evaluate_retrieval(fixture_retriever(), [
            {"query": "solar grant funding", "relevant_ids": ["r1"]},
            {"query": "road repair budget", "relevant_ids": ["r2"]},
        ])
        self.assertEqual(report["n_queries"], 2)
        self.assertEqual(report["macro"]["recall@1"], 1.0)
        self.assertEqual(report["per_query"][0]["ranked_ids"][0], "r1")

    def test_triples_win_tie_loss(self):
        retriever = fixture_retriever()
        report = evaluate_triples(retriever, [
            RelevanceTriple("solar grant", "r1", "r2"),      # win
            RelevanceTriple("solar grant", "r2", "r1"),      # loss
            RelevanceTriple("zzzqqq", "r1", "r2"),           # tie at 0
        ])
        self.assertEqual((report["wins"], report["ties"], report["losses"]),
                         (1, 1, 1))
        self.assertAlmostEqual(report["triple_accuracy"], 0.5)
        self.assertEqual({f["kind"] for f in report["failures"]},
                         {"tie", "loss"})

    def test_triple_validation(self):
        with self.assertRaises(ValueError):
            RelevanceTriple("q", "r1", "r1")
        with self.assertRaises(ValueError):
            evaluate_triples(fixture_retriever(), [])

    def test_hard_negatives_are_top_nonrelevant(self):
        triples = hard_negatives(fixture_retriever(), [
            {"query": "solar", "relevant_ids": ["r1"]}])
        self.assertEqual(len(triples), 1)
        self.assertEqual(triples[0].relevant_id, "r1")
        self.assertEqual(triples[0].distractor_id, "r3")


class MemoryOracleTests(unittest.TestCase):
    def test_audit_passes_all_poisoning_scenarios(self):
        report = audit_memory()
        self.assertTrue(report["passed"], report)
        self.assertEqual(set(report["scenarios"]),
                         set(poisoning_scenarios()))
        self.assertGreater(report["total_steps"], 20)

    def test_oracle_predicts_denied_cross_scope(self):
        oracle = MemoryOracle()
        self.assertEqual(
            oracle.apply(("write", "k", "v", "notes", ["notes"])),
            ("ok", "k"))
        self.assertEqual(oracle.apply(("read", "k", ["profile"])),
                         ("denied",))
        self.assertEqual(oracle.apply(("read", "missing", [])),
                         ("missing",))

    def test_check_sequence_catches_a_broken_memory(self):
        class LeakyMemory(ConsentMemory):
            def read(self, key, granted_scopes):
                entry = self._entries.get(key)
                return entry["value"] if entry else None  # no scope check

        report = check_sequence([
            ("write", "k", "secret", "notes", ["notes"]),
            ("read", "k", []),
        ], memory_factory=LeakyMemory)
        self.assertFalse(report["passed"])
        self.assertEqual(report["mismatches"][0]["step"], 1)

    def test_regrant_does_not_resurrect_in_oracle(self):
        report = check_sequence(
            poisoning_scenarios()
            ["revoke_deletes_and_regrant_does_not_resurrect"])
        self.assertTrue(report["passed"], report)


if __name__ == "__main__":
    unittest.main()
