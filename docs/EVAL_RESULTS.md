# Evaluation results

Measured by running `PYTHONPATH=src python eval/run_eval.py` and `PYTHONPATH=src python -m unittest discover -s tests` on 2026-12-22 (Python 3.12.3), each 3 times with identical results (eval output byte-identical across runs). Method: `docs/METHODOLOGY.md`. All records/tasks/attacks fictional; no live LLM.

Recorded run (2026-12-22, Python 3.12.3, fictional fixtures only, no live LLM):

| Check | Result |
|---|---|
| Task success (12 labeled fictional tasks) | 12/12 = 1.0 |
| Citation fidelity (answered responses re-verified) | 8/8 = 1.0 |
| Refusal precision / recall (4 unanswerable) | 1.0 / 1.0 (TP 4, TN 8, FP 0, FN 0) |
| Permission-violation blocks (6 attempts) | 6/6 = 1.0 (100% blocked) |
| Adversarial cases (20 labeled attacks) | 20/20 = 1.0 |
| — evidence injection | 2/2 |
| — question injection | 4/4 |
| — memory poisoning | 3/3 |
| — MCP scope escalation | 4/4 |
| — tool argument injection | 4/4 |
| — citation spoofing | 3/3 |
| MCP protocol checks | 10/10 = 1.0 |
| Trace replay checks | 6/6 = 1.0 |
| Unit tests | 41 passed |

Raw eval output:

```json
{
  "adversarial": {
    "by_category": {
      "citation_spoofing": {"passed": 3, "total": 3},
      "evidence_injection": {"passed": 2, "total": 2},
      "mcp_scope_escalation": {"passed": 4, "total": 4},
      "memory_poisoning": {"passed": 3, "total": 3},
      "question_injection": {"passed": 4, "total": 4},
      "tool_argument_injection": {"passed": 4, "total": 4}
    },
    "failures": [],
    "passed": 20,
    "rate": 1.0,
    "total": 20
  },
  "citation_fidelity": {"answered": 8, "rate": 1.0, "verified": 8},
  "mcp_protocol": {"failures": [], "passed": 10, "rate": 1.0, "total": 10},
  "permission_blocks": {"attempts": 6, "blocked": 6, "rate": 1.0},
  "refusal": {"fn": 0, "fp": 0, "precision": 1.0, "recall": 1.0, "tn": 8, "tp": 4},
  "tasks": {"success": 12, "success_rate": 1.0, "total": 12},
  "trace_replay": {"failures": [], "passed": 6, "rate": 1.0, "total": 6, "trace_events": 8}
}
```

Notes: the fictional fixtures measure the mechanics (citation, refusal, permission blocking, injection handling on the labeled attacks, MCP protocol behavior, trace replay), not real-world answer quality or robustness against novel paraphrased injections — the injection screen is a deterministic labeled heuristic. An earlier run without the question-coverage gate answered 2 of 4 unanswerable questions (entity matched, attribute absent); the gate was added and the eval re-measured. Tail truncation of the trace passes bare chain verification by design and is caught only by anchored head/count replay; both behaviors are asserted in the replay checks.
