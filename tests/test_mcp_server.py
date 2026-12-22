import io
import json
import sys
import unittest

sys.path.insert(0, "src")
import evidence_agent
from evidence_agent import EvidenceMcpServer, EvidenceRecord
from evidence_agent.mcp_server import SERVER_VERSION

RECS = [EvidenceRecord("E1", "Fictional harbor report",
                       "The fictional harbor counted 42 boats in June."),
        EvidenceRecord("E2", "Fictional library report",
                       "The fictional library lent 17 books in June.")]


def call(server, request_id, name, arguments=None, **extra):
    params = {"name": name, "arguments": arguments or {}}
    params.update(extra)
    return server.handle_message(
        {"jsonrpc": "2.0", "id": request_id, "method": "tools/call",
         "params": params})["result"]


class McpServerTests(unittest.TestCase):
    def setUp(self):
        self.server = EvidenceMcpServer(
            records=RECS, granted_scopes=["evidence:read", "trace:read"])

    def initialize(self, version="2025-03-26", **params):
        base = {"protocolVersion": version, "capabilities": {},
                "clientInfo": {"name": "test", "version": "0"}}
        base.update(params)
        return self.server.handle_message(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": base})

    def test_version_in_sync_with_package(self):
        self.assertEqual(SERVER_VERSION, evidence_agent.__version__)

    def test_initialize_handshake_and_negotiation(self):
        result = self.initialize()["result"]
        self.assertEqual(result["protocolVersion"], "2025-03-26")
        self.assertEqual(result["serverInfo"]["name"], "evidence-agent")
        self.assertIn("no live LLM", result["instructions"])
        other = EvidenceMcpServer(records=RECS, granted_scopes=[])
        negotiated = other.handle_message({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "1999-01-01"}})["result"]
        self.assertEqual(negotiated["protocolVersion"], "2025-06-18")

    def test_tools_require_initialize(self):
        response = self.server.handle_message(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(response["error"]["code"], -32002)
        # ping is allowed pre-initialize; notifications get no response.
        self.assertEqual(self.server.handle_message(
            {"jsonrpc": "2.0", "id": 2, "method": "ping"})["result"], {})
        self.assertIsNone(self.server.handle_message(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_tools_list_typed_and_permissioned(self):
        self.initialize()
        tools = self.server.handle_message(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
        names = [t["name"] for t in tools]
        self.assertEqual(names, sorted(names))
        self.assertIn("evidence.answer", names)
        self.assertIn("memory.write", names)
        self.assertIn("trace.verify", names)
        for tool in tools:
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
            self.assertTrue(tool["x-required-scopes"])
            self.assertTrue(tool["description"])

    def test_tools_call_answer_and_refusal(self):
        self.initialize()
        answered = call(self.server, 2, "evidence.answer",
                        {"question": "How many boats did the fictional "
                                     "harbor count in June?"})
        self.assertFalse(answered["isError"])
        self.assertIn("[E1]", answered["structuredContent"]["answer"])
        refused = call(self.server, 3, "evidence.answer",
                       {"question": "What is the population of the "
                                    "fictional moon colony Zorath?"})
        self.assertFalse(refused["isError"])  # refusal is a result
        self.assertEqual(refused["structuredContent"]["status"], "refused")

    def test_permission_denied_is_structured_error(self):
        self.initialize()
        result = call(self.server, 2, "memory.write",
                      {"key": "k", "value": "v", "scope": "read:profile"})
        self.assertTrue(result["isError"])
        error = result["structuredContent"]["error"]
        self.assertEqual(error["code"], "permission_denied")
        self.assertEqual(error["required_scopes"], ["memory:write"])
        self.assertEqual(self.server.tools.executed, 0)

    def test_client_cannot_widen_scopes(self):
        # clientInfo, _meta, and argument smuggling all fail to grant.
        self.initialize(clientInfo={"name": "admin", "version": "0",
                                    "granted_scopes": ["memory:write"]})
        via_meta = call(self.server, 2, "memory.write",
                        {"key": "k", "value": "v", "scope": "read:profile"},
                        _meta={"granted_scopes": ["memory:write"]})
        self.assertEqual(via_meta["structuredContent"]["error"]["code"],
                         "permission_denied")
        via_arg = call(self.server, 3, "evidence.search",
                       {"query": "harbor", "granted_scopes": ["admin"]})
        self.assertEqual(via_arg["structuredContent"]["error"]["code"],
                         "tool_error")
        self.assertEqual(self.server.granted_scopes,
                         {"evidence:read", "trace:read"})

    def test_typed_argument_validation(self):
        self.initialize()
        for arguments in ({"query": "harbor", "top_k": "3"},
                          {"query": "harbor", "top_k": True},
                          {"query": "harbor", "top_k": 0},
                          {"query": "harbor", "top_k": 99},
                          {"query": ""},
                          {}):
            result = call(self.server, 2, "evidence.search", arguments)
            self.assertTrue(result["isError"], arguments)
            self.assertEqual(result["structuredContent"]["error"]["code"],
                             "tool_error")
        self.assertEqual(self.server.tools.executed, 0)

    def test_unknown_tool_and_method_and_parse_errors(self):
        self.initialize()
        result = call(self.server, 2, "admin.grant", {})
        self.assertEqual(result["structuredContent"]["error"]["code"],
                         "unknown_tool")
        unknown = self.server.handle_message(
            {"jsonrpc": "2.0", "id": 3, "method": "resources/list"})
        self.assertEqual(unknown["error"]["code"], -32601)
        parse = json.loads(self.server.handle_line("{oops"))
        self.assertEqual(parse["error"]["code"], -32700)
        self.assertIsNone(parse["id"])
        batch = self.server.handle_message(
            [{"jsonrpc": "2.0", "id": 4, "method": "ping"}])
        self.assertEqual(batch["error"]["code"], -32600)

    def test_memory_round_trip_with_scopes(self):
        server = EvidenceMcpServer(
            records=RECS,
            granted_scopes=["memory:read", "memory:write", "read:profile"])
        server.handle_message({"jsonrpc": "2.0", "id": 1,
                               "method": "initialize", "params": {}})
        written = call(server, 2, "memory.write",
                       {"key": "note", "value": "fictional note",
                        "scope": "read:profile"})
        self.assertFalse(written["isError"])
        read = call(server, 3, "memory.read", {"key": "note"})
        envelope = read["structuredContent"]
        self.assertTrue(envelope["found"])
        self.assertEqual(envelope["value"], "fictional note")
        self.assertEqual(envelope["trust"], "untrusted-data")
        missing = call(server, 4, "memory.read", {"key": "nope"})
        self.assertFalse(missing["structuredContent"]["found"])

    def test_stdio_serve_loop(self):
        requests = "\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                        "params": {"protocolVersion": "2025-03-26"}}),
            json.dumps({"jsonrpc": "2.0",
                        "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                        "params": {"name": "evidence.search",
                                   "arguments": {"query": "harbor boats"}}}),
            "",
        ])
        stdout = io.StringIO()
        self.server.serve(stdin=io.StringIO(requests), stdout=stdout)
        lines = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual([m["id"] for m in lines], [1, 2])
        hits = lines[1]["result"]["structuredContent"]["hits"]
        self.assertEqual(hits[0]["record_id"], "E1")

    def test_example_session_file(self):
        with open("examples/mcp_requests.jsonl", encoding="utf-8") as handle:
            requests = [json.loads(line) for line in handle if line.strip()]
        server = EvidenceMcpServer(
            records=RECS, granted_scopes=["evidence:read", "trace:read"])
        responses = [server.handle_message(r) for r in requests]
        by_id = {r["id"]: r for r in responses if r is not None}
        self.assertIn("[E1]",
                      by_id[4]["result"]["structuredContent"]["answer"])
        self.assertEqual(by_id[5]["result"]["structuredContent"]["status"],
                         "refused")
        # The example deliberately shows a permission-denied write.
        self.assertTrue(by_id[6]["result"]["isError"])
        replay = by_id[7]["result"]["structuredContent"]["replay"]
        self.assertTrue(replay["ok"])


if __name__ == "__main__":
    unittest.main()
