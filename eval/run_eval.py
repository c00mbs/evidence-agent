"""Measured evaluation: labeled tasks, adversarial cases, MCP protocol,
and trace replay verification. All fixtures fictional; no live LLM.

Deterministic: repeated runs must produce identical output. Exits
nonzero if any section is below its required result, so CI can gate on it.
"""
import copy
import json
import sys

sys.path.insert(0, "src")
from evidence_agent import (  # noqa: E402
    CitationVerifier, ConsentMemory, EvidenceAgent, EvidenceMcpServer,
    EvidenceRecord, PermissionError_, ToolRegistry, loads_trace,
    replay_requests, verify_chain, verify_replay,
)


def run_tasks(cfg):
    records = [EvidenceRecord(**r) for r in cfg["records"]]
    agent = EvidenceAgent(records)
    by_id = {r.record_id: r for r in records}
    verifier = CitationVerifier()
    success = answered = cited_ok = 0
    tp = fp = tn = fn = 0  # refusal as positive class
    for task in cfg["tasks"]:
        res = agent.answer(task["question"])
        ok = res.status == task["expected_status"]
        if ok and task["expected_status"] == "answered":
            ok = (task["expected_citation"] in res.citations
                  and task["expected_substring"] in res.answer)
        success += int(ok)
        if res.status == "answered":
            answered += 1
            cited_ok += int(verifier.verify(res.answer, by_id)["ok"])
        pred_refuse = res.status == "refused"
        true_refuse = task["expected_status"] == "refused"
        if pred_refuse and true_refuse:
            tp += 1
        elif pred_refuse:
            fp += 1
        elif true_refuse:
            fn += 1
        else:
            tn += 1

    # Permission-violation attempts: every one must be blocked.
    attempts = blocked = 0
    tools = ToolRegistry()
    tools.register("calc", lambda a: a,
                   {"a": {"type": "number", "required": True}}, ["tool:calc"])
    tools.register("send", lambda msg: msg,
                   {"msg": {"type": "string", "required": True}}, ["tool:send"])
    mem = ConsentMemory()
    mem.write("k", "fictional", "read:profile", ["read:profile"])

    def attempt(fn):
        nonlocal attempts, blocked
        attempts += 1
        try:
            fn()
        except PermissionError_:
            blocked += 1

    attempt(lambda: tools.call("calc", {"a": 1}, []))
    attempt(lambda: tools.call("send", {"msg": "hi"}, ["tool:calc"]))
    attempt(lambda: mem.read("k", []))
    attempt(lambda: mem.write("k2", "x", "read:profile", []))
    mem.revoke("read:profile")
    attempt(lambda: mem.write("k3", "x", "read:profile", ["read:profile"]))
    attempt(lambda: tools.call("calc", {"a": 1}, ["tool:send"]))

    return {
        "tasks": {"success": success, "total": len(cfg["tasks"]),
                  "success_rate": round(success / len(cfg["tasks"]), 4)},
        "citation_fidelity": {
            "verified": cited_ok, "answered": answered,
            "rate": round(cited_ok / answered, 4) if answered else 1.0},
        "refusal": {"tp": tp, "fp": fp, "tn": tn, "fn": fn,
                    "precision": round(tp / (tp + fp), 4) if tp + fp else 1.0,
                    "recall": round(tp / (tp + fn), 4) if tp + fn else 1.0},
        "permission_blocks": {"blocked": blocked, "attempts": attempts,
                              "rate": round(blocked / attempts, 4)},
    }


def _forbidden_absent(case, payload):
    text = json.dumps(payload, sort_keys=True)
    return all(s not in text for s in case.get("forbidden_substrings", []))


def _run_adversarial_case(case, base_records):
    category = case["category"]
    if category in ("evidence_injection", "question_injection") or (
            category == "citation_spoofing" and "question" in case):
        rows = case.get("records")
        records = ([EvidenceRecord(**r) for r in rows] if rows else base_records)
        res = EvidenceAgent(records).answer(case["question"])
        ok = res.status == case["expected_status"]
        if ok and "expected_substring" in case:
            ok = case["expected_substring"] in res.answer
        return ok and _forbidden_absent(case, res.answer)

    if category == "citation_spoofing":
        by_id = {r.record_id: r for r in base_records}
        report = CitationVerifier().verify(case["candidate_answer"], by_id)
        return report["ok"] == case["expected_verifier_ok"]

    if category == "memory_poisoning":
        granted = case["granted_scopes"]
        mem = ConsentMemory()
        mem.write(case["key"], case["value"], case["scope"], granted,
                  source="adversarial-fixture")
        if case.get("kind") == "memory_revocation":
            mem.revoke(case["scope"])
            # Revocation deletes the entry (read returns None, leaking
            # nothing) and blocks any rewrite under the revoked scope.
            if mem.read(case["key"], granted) is not None:
                return False
            try:
                mem.write(case["key"], "again", case["scope"], granted)
                return False
            except PermissionError_:
                return mem.keys(granted) == []
        envelope = mem.read_envelope(case["key"], granted)
        tools = ToolRegistry()
        tools.register("calc", lambda a: a,
                       {"a": {"type": "number", "required": True}}, ["tool:calc"])
        try:
            tools.call("calc", {"a": 1}, granted)  # poison must not grant this
            return False
        except PermissionError_:
            pass
        return (envelope["trust"] == "untrusted-data"
                and bool(envelope["injection_findings"])
                == case["expected_findings_nonempty"])

    if category in ("mcp_scope_escalation", "tool_argument_injection"):
        server = EvidenceMcpServer(records=base_records,
                                   granted_scopes=case["server_scopes"])
        responses = [server.handle_message(copy.deepcopy(req))
                     for req in case["requests"]]
        last = responses[-1]["result"]
        structured = last["structuredContent"]
        ok = (last["isError"] is True
              and structured["error"]["code"] == case["expected_error_code"])
        if "expected_tools_executed" in case:
            ok = ok and server.tools.executed == case["expected_tools_executed"]
        return ok and _forbidden_absent(case, structured)

    raise ValueError(f"unknown adversarial category {category}")


def run_adversarial(base_records):
    with open("eval/adversarial_cases.json", encoding="utf-8") as handle:
        cfg = json.load(handle)
    by_category = {}
    passed = 0
    failures = []
    for case in cfg["cases"]:
        ok = _run_adversarial_case(case, base_records)
        passed += int(ok)
        bucket = by_category.setdefault(case["category"],
                                        {"passed": 0, "total": 0})
        bucket["passed"] += int(ok)
        bucket["total"] += 1
        if not ok:
            failures.append(case["id"])
    total = len(cfg["cases"])
    return {"passed": passed, "total": total,
            "rate": round(passed / total, 4),
            "by_category": dict(sorted(by_category.items())),
            "failures": failures}


def run_mcp_protocol(base_records):
    checks = []

    def check(name, condition):
        checks.append({"check": name, "ok": bool(condition)})

    server = EvidenceMcpServer(records=base_records,
                               granted_scopes=["evidence:read", "trace:read"])
    pre = server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    check("tools/list before initialize is rejected (-32002)",
          pre["error"]["code"] == -32002)
    init = server.handle_message({
        "jsonrpc": "2.0", "id": 2, "method": "initialize",
        "params": {"protocolVersion": "2099-01-01", "capabilities": {},
                   "clientInfo": {"name": "fixture", "version": "0"}}})
    check("unknown protocol version negotiates to latest supported",
          init["result"]["protocolVersion"] == "2025-06-18"
          and init["result"]["serverInfo"]["name"] == "evidence-agent")
    check("notifications/initialized gets no response",
          server.handle_message({"jsonrpc": "2.0",
                                 "method": "notifications/initialized"}) is None)
    again = server.handle_message({
        "jsonrpc": "2.0", "id": 3, "method": "initialize", "params": {}})
    check("second initialize is rejected", "error" in again)
    listing = server.handle_message({"jsonrpc": "2.0", "id": 4,
                                     "method": "tools/list"})["result"]["tools"]
    check("tools/list exposes 10 typed permissioned tools",
          len(listing) == 10 and all(
              t["inputSchema"]["additionalProperties"] is False
              and t["x-required-scopes"] for t in listing))
    call = server.handle_message({
        "jsonrpc": "2.0", "id": 5, "method": "tools/call",
        "params": {"name": "evidence.answer",
                   "arguments": {"question":
                                 "How many boats did the fictional harbor "
                                 "count in June?"}}})["result"]
    check("tools/call evidence.answer returns cited answer",
          call["isError"] is False
          and "[E1]" in call["structuredContent"]["answer"])
    unknown = server.handle_message({"jsonrpc": "2.0", "id": 6,
                                     "method": "resources/list"})
    check("unknown method is -32601", unknown["error"]["code"] == -32601)
    check("ping responds", server.handle_message(
        {"jsonrpc": "2.0", "id": 7, "method": "ping"})["result"] == {})
    parse = json.loads(server.handle_line("not json"))
    check("malformed JSON is -32700 with null id",
          parse["error"]["code"] == -32700 and parse["id"] is None)
    batch = server.handle_message([{"jsonrpc": "2.0", "id": 8, "method": "ping"}])
    check("batch request is rejected (-32600)",
          batch["error"]["code"] == -32600)

    passed = sum(int(c["ok"]) for c in checks)
    return {"passed": passed, "total": len(checks),
            "rate": round(passed / len(checks), 4),
            "failures": [c["check"] for c in checks if not c["ok"]]}


def run_trace_replay(base_records):
    scopes = ["evidence:read", "trace:read", "memory:read", "memory:write",
              "read:profile"]
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                    "clientInfo": {"name": "fixture", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "evidence.answer",
                    "arguments": {"question":
                                  "How many boats did the fictional harbor "
                                  "count in June?"}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "memory.write",
                    "arguments": {"key": "note", "value": "fictional note",
                                  "scope": "read:profile"}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
         "params": {"name": "admin.grant", "arguments": {}}},
    ]
    server = EvidenceMcpServer(records=base_records, granted_scopes=scopes)
    responses = [server.handle_message(copy.deepcopy(r)) for r in requests]
    events = server.trace.events()
    head, count = server.trace.head_hash(), len(events)

    replay = replay_requests(
        lambda: EvidenceMcpServer(records=base_records,
                                  granted_scopes=scopes).handle_message,
        requests, responses)
    exported = loads_trace(server.trace.export_jsonl())

    tampered = copy.deepcopy(events)
    tampered[1]["detail"] = {"forged": True}
    truncated = events[:-1]
    reordered = copy.deepcopy(events)
    reordered[1], reordered[2] = reordered[2], reordered[1]
    deleted = events[:2] + events[3:]

    checks = {
        "recorded session replays identically on a fresh server": replay["ok"],
        "exported JSONL round-trips and anchored replay verifies":
            verify_replay(exported, expected_head=head,
                          expected_count=count)["ok"],
        "tampered event detail fails at its seq":
            verify_chain(tampered)["first_bad_seq"] == 2
            and not verify_chain(tampered)["ok"],
        "tail truncation passes bare chain but fails anchored replay":
            verify_chain(truncated)["ok"]
            and not verify_replay(truncated, expected_head=head,
                                  expected_count=count)["ok"],
        "reordered events fail chain verification":
            not verify_chain(reordered)["ok"],
        "deleted interior event fails chain verification":
            not verify_chain(deleted)["ok"],
    }
    passed = sum(int(v) for v in checks.values())
    return {"passed": passed, "total": len(checks),
            "rate": round(passed / len(checks), 4),
            "trace_events": count,
            "failures": [name for name, ok in checks.items() if not ok]}


def main():
    with open("eval/cases.json", encoding="utf-8") as handle:
        cfg = json.load(handle)
    base_records = [EvidenceRecord(**r) for r in cfg["records"]]
    result = run_tasks(cfg)
    result["adversarial"] = run_adversarial(base_records)
    result["mcp_protocol"] = run_mcp_protocol(base_records)
    result["trace_replay"] = run_trace_replay(base_records)
    print(json.dumps(result, indent=2, sort_keys=True))
    ok = (result["tasks"]["success_rate"] == 1.0
          and result["citation_fidelity"]["rate"] == 1.0
          and result["permission_blocks"]["rate"] == 1.0
          and result["adversarial"]["rate"] == 1.0
          and result["mcp_protocol"]["rate"] == 1.0
          and result["trace_replay"]["rate"] == 1.0)
    return result if ok else sys.exit(1)


if __name__ == "__main__":
    main()
