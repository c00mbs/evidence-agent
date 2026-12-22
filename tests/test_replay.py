import copy
import itertools
import sys
import unittest

sys.path.insert(0, "src")
from evidence_agent import (EvidenceMcpServer, EvidenceRecord, TraceLog,
                            loads_trace, replay_requests, summarize_trace,
                            verify_chain, verify_replay)

RECS = [EvidenceRecord("E1", "Fictional harbor report",
                       "The fictional harbor counted 42 boats in June.")]


def make_trace():
    counter = itertools.count(1)
    trace = TraceLog(clock=lambda: next(counter))
    trace.record("mcp.initialize", {"protocol_version": "2025-03-26"})
    trace.record("tool.call", {"tool": "evidence.answer", "args": ["question"]})
    trace.record("tool.blocked", {"tool": "memory.write",
                                  "missing_scopes": ["memory:write"]})
    trace.record("refuse", {"reason": "insufficient evidence"})
    return trace


class ChainVerificationTests(unittest.TestCase):
    def test_valid_chain_and_summary(self):
        trace = make_trace()
        report = verify_chain(trace.events())
        self.assertTrue(report["ok"])
        self.assertEqual(report["checked"], 4)
        self.assertEqual(report["head_hash"], trace.head_hash())
        self.assertTrue(trace.verify())
        summary = summarize_trace(trace.events())
        self.assertEqual(summary["tools_executed"], 1)
        self.assertEqual(summary["tools_blocked"], 1)
        self.assertEqual(summary["refusals"], 1)

    def test_tamper_detected_at_seq(self):
        events = make_trace().events()
        events[1]["detail"] = {"tool": "admin.grant"}
        report = verify_chain(events)
        self.assertFalse(report["ok"])
        self.assertEqual(report["first_bad_seq"], 2)

    def test_reorder_and_delete_detected(self):
        events = make_trace().events()
        reordered = copy.deepcopy(events)
        reordered[1], reordered[2] = reordered[2], reordered[1]
        self.assertFalse(verify_chain(reordered)["ok"])
        deleted = events[:1] + events[2:]
        self.assertFalse(verify_chain(deleted)["ok"])

    def test_truncation_needs_anchor(self):
        trace = make_trace()
        truncated = trace.events()[:-1]
        # Honest limit: a bare chain cannot see tail truncation...
        self.assertTrue(verify_chain(truncated)["ok"])
        # ...but anchored replay against head/count catches it.
        anchored = verify_replay(truncated, expected_head=trace.head_hash(),
                                 expected_count=4)
        self.assertFalse(anchored["ok"])
        self.assertTrue(anchored["anchored"])
        full = verify_replay(trace.events(), expected_head=trace.head_hash(),
                             expected_count=4)
        self.assertTrue(full["ok"])

    def test_jsonl_round_trip(self):
        trace = make_trace()
        restored = TraceLog.from_jsonl(trace.export_jsonl())
        self.assertTrue(restored.verify())
        self.assertEqual(restored.head_hash(), trace.head_hash())
        self.assertEqual(loads_trace(trace.export_jsonl()), trace.events())
        with self.assertRaises(ValueError):
            loads_trace("{not json}\n")

    def test_empty_and_malformed(self):
        self.assertTrue(verify_chain([])["ok"])
        self.assertFalse(verify_chain("nope")["ok"])
        self.assertFalse(verify_chain([{"seq": 1}])["ok"])


class RequestReplayTests(unittest.TestCase):
    REQUESTS = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "evidence.answer",
                    "arguments": {"question": "How many boats did the "
                                              "fictional harbor count "
                                              "in June?"}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "trace.verify", "arguments": {}}},
    ]

    def factory(self):
        return EvidenceMcpServer(
            records=RECS,
            granted_scopes=["evidence:read", "trace:read"]).handle_message

    def test_recorded_session_replays_identically(self):
        handler = self.factory()
        responses = [handler(copy.deepcopy(r)) for r in self.REQUESTS]
        report = replay_requests(self.factory, self.REQUESTS, responses)
        self.assertTrue(report["ok"])
        self.assertEqual(report["matched"], len(self.REQUESTS))

    def test_replay_reports_mismatch(self):
        handler = self.factory()
        responses = [handler(copy.deepcopy(r)) for r in self.REQUESTS]
        responses[2] = {"jsonrpc": "2.0", "id": 2, "result": {"forged": True}}
        report = replay_requests(self.factory, self.REQUESTS, responses)
        self.assertFalse(report["ok"])
        self.assertEqual(report["mismatches"][0]["index"], 2)


if __name__ == "__main__":
    unittest.main()
