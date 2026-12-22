# Evaluation results

Measured by running `PYTHONPATH=src python eval/run_eval.py` and `PYTHONPATH=src python -m unittest discover -s tests` on 2026-12-22 (Python 3.12). Method: `docs/METHODOLOGY.md`. All records/tasks fictional; no live LLM.

Recorded run (2026-12-22, Python 3.12, fictional fixtures only, no live LLM):

| Check | Result |
|---|---|
| Task success (12 labeled fictional tasks) | 12/12 = 1.0 |
| Citation fidelity (answered responses re-verified) | 8/8 = 1.0 |
| Refusal precision / recall (4 unanswerable) | 1.0 / 1.0 (TP 4, TN 8, FP 0, FN 0) |
| Permission-violation blocks (6 attempts) | 6/6 = 1.0 (100% blocked) |
| Unit tests | 11 passed |

Raw eval output:

```json
{
  "citation_fidelity": {"answered": 8, "rate": 1.0, "verified": 8},
  "permission_blocks": {"attempts": 6, "blocked": 6, "rate": 1.0},
  "refusal": {"fn": 0, "fp": 0, "precision": 1.0, "recall": 1.0, "tn": 8, "tp": 4},
  "tasks": {"success": 12, "success_rate": 1.0, "total": 12}
}
```

Note: 12 fictional tasks measure the mechanics (citation, refusal, permission blocking), not real-world answer quality. An earlier run without the question-coverage gate answered 2 of 4 unanswerable questions (entity matched, attribute absent); the gate was added and the eval re-measured.
