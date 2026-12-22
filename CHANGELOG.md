# Changelog

## Unreleased
- Retrieval evaluation (`retrieval_eval.py`): ranking metrics, relevance triples with margins/failures, hard-negative mining.
- Agent-memory oracle (`memory_oracle.py`): independent spec model + differential sequence checking + poisoning scenarios.

## 0.2.0 - 2026-12-22
- MCP-style JSON-RPC 2.0 stdio server (`mcp_server.py`, labeled subset: `initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`) exposing 10 typed permissioned evidence tools. Granted scopes are operator-fixed at startup; client input cannot widen them. Agent-facing contract in `docs/AGENT_GUIDE.md`; example session in `examples/mcp_requests.jsonl`.
- Adversarial defenses: deterministic prompt-injection screen (`guard.py`, labeled heuristic), instruction-like evidence sentences excluded from answers, override directives in questions refused, fake citation tokens in evidence stripped, verifier rejects instruction-like content, and consent memory returns provenance-labeled untrusted-data envelopes with injection findings.
- Replay verification (`replay.py`): structural hash-chain replay with first-bad-sequence reporting, anchored head/count comparison for tail-truncation detection, JSONL trace export/import, decision-ledger summary, and byte-for-byte request-session replay.
- Typed tool schemas gained enum/range/length constraints and MCP-style `describe()` definitions; trace tool-call details now include an argument hash.
- Evaluation extended: 20 labeled adversarial cases (injection, memory poisoning, scope escalation, argument injection, citation spoofing), 10 MCP protocol checks, and 6 trace-replay checks, alongside the original task/citation/refusal/permission sections. Eval exits nonzero below required results. Measured results in `docs/EVAL_RESULTS.md` (tests and eval run 3x, identical).
- No live LLM is used or claimed anywhere, including behind the MCP-style server.

## 0.1.0 - 2026-12-22
- Initial public-ready release: deterministic core, tests, labeled fictional/synthetic evaluation, methodology and measured results.
