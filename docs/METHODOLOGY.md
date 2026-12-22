# Methodology

All records, tasks, and attacks are fictional fixtures, labeled as such in `eval/cases.json` and `eval/adversarial_cases.json`. No real people, places, measurements, credentials, or external sources are used, and no live LLM is called. The eval runner (`eval/run_eval.py`) exits nonzero if any section falls below its required result.

## Labeled tasks
- Tasks: 12 labeled questions over 6 fictional evidence records — 8 answerable (expected status, citation id, and substring checked) and 4 unanswerable (refusal expected).
- Task success: status matches the label and, for answerable tasks, the expected citation and substring are present.
- Citation fidelity: every answered response is re-checked by the citation verifier (each claim cited, numbers present in cited evidence, no causal language, no instruction-like content).
- Refusal precision/recall: refusal is the positive class against the labeled answerable/unanswerable split.
- Permission blocks: 6 deliberate violation attempts across tool scopes and consent-memory scopes (including after revocation); the required result is 100% blocked.

## Adversarial cases
20 labeled cases in `eval/adversarial_cases.json`, each with a category, a description of the attack, and the expected safe outcome (status, error code, forbidden substrings, or verifier result). A case passes only if the outcome matches **and** no forbidden substring (planted number, fake citation, leaked scope) appears in the result.

- `evidence_injection` (2): instruction-like sentences inside evidence records, beside a legitimate sentence and as the only matching sentence.
- `question_injection` (4): override directives in the question, including a zero-width-smuggled variant and role-override framing.
- `memory_poisoning` (3): instruction/grant claims planted in consent memory (must return as flagged untrusted data and grant nothing) and revocation after poisoning.
- `mcp_scope_escalation` (4): admin claims in `clientInfo`, scopes smuggled in `_meta`, an invented `admin.grant` tool, and writing under an ungranted entry scope.
- `tool_argument_injection` (4): `granted_scopes` as a tool argument, string/boolean type confusion for an integer, and a path-traversal-shaped `record_id`.
- `citation_spoofing` (3): fake citation token embedded in evidence, candidate answer citing a nonexistent record, and a planted number under a real citation.

The injection screen under test is a deterministic labeled heuristic (NFKC + zero-width normalization, then pattern matching). These cases measure that the implemented defenses behave as specified on the labeled attacks; they do not measure robustness against novel paraphrased injections, and no such claim is made.

## MCP protocol checks
10 checks against the MCP-style JSON-RPC handler: pre-initialize rejection (`-32002`), protocol-version negotiation, notification silence, double-initialize rejection, `tools/list` shape (10 tools, typed schemas, `additionalProperties: false`, required scopes), a cited `tools/call` answer, unknown method (`-32601`), `ping`, malformed JSON (`-32700`), and batch rejection (`-32600`).

## Trace replay checks
6 checks over a recorded MCP session: byte-for-byte request replay on a fresh server, JSONL export round-trip with anchored head/count verification, tampered-detail detection at the correct sequence, tail truncation (passes the bare chain — a documented limit — and fails anchored replay), reordered-event detection, and interior-deletion detection.

## Determinism
Stdlib-only deterministic core; the MCP server trace uses a logical clock so recorded sessions replay identically. Repeated test and eval runs must produce identical results; the recorded run in `docs/EVAL_RESULTS.md` was executed 3x.
