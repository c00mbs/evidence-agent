import sys, unittest
sys.path.insert(0, "src")
from evidence_agent import (EvidenceAgent, EvidenceRecord, ToolRegistry,
                            ConsentMemory, PermissionError_, TraceLog)
from evidence_agent.session import AgentSession, batch_answer

RECS = [EvidenceRecord("E1", "Harbor", "The fictional harbor counted 42 boats in June."),
        EvidenceRecord("E2", "Library", "The fictional library lent 17 books in June.")]


class T(unittest.TestCase):
    def setUp(self):
        self.trace = TraceLog()
        tools = ToolRegistry(trace=self.trace)
        tools.register("calc", lambda a: a * 2,
                       {"a": {"type": "number", "required": True}}, ["tool:calc"])
        self.session = AgentSession(EvidenceAgent(RECS, trace=self.trace), tools,
                                    ConsentMemory(trace=self.trace),
                                    ["tool:calc", "read:profile"], trace=self.trace)

    def test_session_ask_tool_memory_and_summary(self):
        result = self.session.ask("How many boats did the fictional harbor count in June?")
        self.assertEqual(result.status, "answered")
        self.assertEqual(self.session.call_tool("calc", {"a": 21}), 42)
        self.session.remember("name", "Fictional Person", "read:profile")
        self.assertEqual(self.session.recall("name"), "Fictional Person")
        summary = self.session.summary()
        self.assertEqual(summary["answered"], 1)
        self.assertEqual(summary["tools_executed"], 1)
        self.assertTrue(self.trace.verify())

    def test_session_cannot_widen_scopes(self):
        with self.assertRaises(PermissionError_):
            self.session.remember("secret", "x", "read:admin")

    def test_batch_answer_counts(self):
        out = batch_answer(EvidenceAgent(RECS), [
            "How many boats did the fictional harbor count in June?",
            "What is the population of the fictional moon colony Zorath?",
        ])
        self.assertEqual(out["answered"], 1)
        self.assertEqual(out["refused"], 1)
        self.assertEqual(out["citations"], ["E1"])


if __name__ == "__main__":
    unittest.main()
