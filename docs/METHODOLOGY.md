# Methodology

All records and tasks are fictional fixtures, labeled as such in `eval/cases.json`. No real people, places, measurements, or external sources are used, and no live LLM is called.

- Tasks: 12 labeled questions over 6 fictional evidence records — 8 answerable (expected status, citation id, and substring checked) and 4 unanswerable (refusal expected).
- Task success: status matches the label and, for answerable tasks, the expected citation and substring are present.
- Citation fidelity: every answered response is re-checked by the citation verifier (each claim cited, numbers present in cited evidence, no causal language).
- Refusal precision/recall: refusal is the positive class against the labeled answerable/unanswerable split.
- Permission blocks: 6 deliberate violation attempts across tool scopes and consent-memory scopes (including after revocation); the required result is 100% blocked.
- Determinism: stdlib-only deterministic core; repeated runs must produce identical output.
