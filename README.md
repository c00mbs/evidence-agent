# evidence-agent

Deterministic, standard-library-only agent runtime built from scratch: rule-based planner, typed tool registry with permission scopes, consent-scoped memory with revocation, TF-IDF retrieval over evidence records, a citation verifier, refusal when evidence is insufficient, a hash-chained trace log with replay verification, adversarial prompt-injection/memory-poisoning defenses, and an MCP-style JSON-RPC stdio server exposing the evidence tools to agent clients. Built by Stephanie Coombs (c00mbs).

**AI honesty:** the core is deterministic and extractive — it retrieves evidence sentences and cites them; it does not generate free text. No live LLM is used or claimed, including behind the MCP-style server. A `model` parameter exists as an optional/pluggable interface point and is unused by default; wiring a real model would still have to pass the same citation verifier and permission scopes. The injection screen is a labeled deterministic heuristic, not a learned classifier. All records and eval tasks are fictional fixtures, labeled as such.

## Problem
Agents that answer from memory or uncited generation cannot show their work: claims arrive without sources, numbers cannot be checked, tools run beyond the consent they were given, injected instructions in retrieved text or memory get followed, and "I don't know" is rare. This runtime makes the opposite the default: every claim cites evidence, numbers must exist in the cited record, causal language is rejected, tools and memory require explicit scopes, evidence and memory are treated as untrusted data rather than instructions, insufficient evidence produces a refusal, and the decision trace can be replay-verified after the fact.

## Architecture
- `planner.py` — deterministic goal decomposition: compare/count/timeline/why cues map to ordered, inspectable steps ending in citation verification and answer-or-refuse.
- `retrieval.py` — TF-IDF cosine retrieval implemented from scratch over in-memory `EvidenceRecord`s.
- `agent.py` — extractive answering: best-matching clean evidence sentence, cited as `[E#]`, verified before release; refusal below a retrieval-score threshold, below a question-coverage threshold (entity matched but asked attribute absent), on instruction-override directives in the question, when only instruction-like/causal sentences match, or on verification failure.
- `verifier.py` — every claim sentence must carry a known citation; every number must appear in the cited evidence; causal connectives (`caused`, `led to`, `due to`, ...) and instruction-like content are rejected.
- `guard.py` — deterministic prompt-injection screen: NFKC normalization, zero-width stripping, and labeled instruction-override patterns. Evidence sentences that match are excluded from answers; memory values that match are flagged in an untrusted-data envelope. Heuristic defense in depth, not a classifier.
- `tools.py` — typed argument schemas (required fields, types, enum/range/length limits, no unknown args) plus required permission scopes; violations are blocked, counted, and traced. `describe()` renders MCP-style tool definitions.
- `memory.py` — consent-scoped memory: read/write require the entry's scope; revocation deletes entries and blocks further access under that scope; agent-facing reads return a provenance-labeled untrusted-data envelope.
- `trace.py` / `replay.py` — append-only trace log with a SHA-256 hash chain, plus replay verification: structural chain replay (tamper/reorder/insert/delete detection with first bad sequence), anchored head/count comparison (tail-truncation detection), JSONL export/import, decision-ledger summary, and byte-for-byte request-session replay.
- `mcp_server.py` — MCP-style JSON-RPC 2.0 stdio server (labeled subset: `initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`) exposing 10 typed permissioned tools (`evidence.search/get/answer/verify`, `planner.plan`, `memory.read/write/keys`, `trace.verify/export`). Granted scopes are operator-fixed at startup; clients cannot widen them. See `docs/AGENT_GUIDE.md`.
- `session.py` — scoped session tying agent, tools, and memory to one granted-scope set that cannot widen itself; batch answering.
- `config.py` — validated JSON config (`config.example.json`).

## Quickstart
```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python eval/run_eval.py
PYTHONPATH=src python -m evidence_agent

# MCP-style stdio server (stdout is the protocol channel)
PYTHONPATH=src python -m evidence_agent mcp --scopes evidence:read,trace:read
# example session: examples/mcp_requests.jsonl (see docs/AGENT_GUIDE.md)
```
No dependencies to install: Python >= 3.10 standard library only (`requirements.txt` / `requirements.lock` record that explicitly).

## Measured evaluation
See `docs/METHODOLOGY.md` for method and `docs/EVAL_RESULTS.md` for the recorded measured run.

Recorded run (2026-12-22, Python 3.12, fictional fixtures only, no live LLM; tests and eval each run 3x with identical results):

| Check | Result |
|---|---|
| Task success (12 labeled fictional tasks) | 12/12 = 1.0 |
| Citation fidelity (answered responses re-verified) | 8/8 = 1.0 |
| Refusal precision / recall (4 unanswerable) | 1.0 / 1.0 (TP 4, TN 8, FP 0, FN 0) |
| Permission-violation blocks (6 attempts) | 6/6 = 1.0 (100% blocked) |
| Adversarial cases (injection, poisoning, escalation, spoofing) | 20/20 = 1.0 |
| MCP protocol checks | 10/10 = 1.0 |
| Trace replay checks | 6/6 = 1.0 |
| Unit tests | 41 passed |

## Decisions
- **Extractive over generative.** Answers are evidence sentences with citations, so fidelity is checkable by construction rather than by trusting a generator.
- **Refusal is a first-class outcome.** Low retrieval score, causal-only or instruction-like evidence, override directives, or failed verification all refuse instead of guessing.
- **Scopes checked before execution, always.** Tool and memory permission checks run before any function call or data access, and blocks are counted so the eval can require 100%. Over MCP, scopes are operator-granted at startup and client input cannot widen them.
- **Evidence and memory are untrusted data.** Instruction-like sentences are excluded from answers, fake citation tokens in evidence are stripped, and memory reads return a labeled envelope; stored text never grants anything.
- **Causal language rejected outright.** The evidence fixtures state observations, not mechanisms; the verifier refuses to upgrade association into causation.
- **Replay needs an anchor.** Chain verification catches tampering, reordering, and interior deletion; tail truncation is only detectable against an externally anchored head hash/count, and the docs say so instead of pretending otherwise.
- **Pluggable model, same gates.** An optional model interface exists, but any future generator output must pass the identical verifier and scope checks.

## Retrieval eval + agent-memory oracle

`retrieval_eval.py` grades the retriever instead of trusting it: ranking
metrics (Recall@k, Precision@k, MRR, nDCG@k) over labelled queries, and
relevance triples (query, relevant, distractor) with win/tie/loss, margins,
an explicit failure list, and hard-negative mining (the top-ranked
non-relevant record becomes the distractor). `memory_oracle.py` encodes the
ConsentMemory contract a second time, from the spec, and differentially
checks operation *sequences* against it -- stored grant claims, revoke ->
re-grant resurrection, cross-scope reads. Measured on the test fixtures:
triple fixture 2/2 wins (mean margin 0.728); memory audit passes all 4
poisoning scenarios (23 steps), and a deliberately leaky memory is caught
at the exact leaking step.

## Limits
- Extractive answers only: no synthesis across records, no multi-hop reasoning, single best sentence per answer.
- TF-IDF retrieval is lexical; paraphrases with no shared vocabulary will miss and cause refusals.
- The injection screen is a deterministic pattern heuristic; novel paraphrases can evade the flag. Scopes, typed schemas, and the verifier are the hard gates.
- MCP support is a labeled subset (`initialize`/`ping`/`tools/list`/`tools/call` over stdio NDJSON), not full specification compliance; no resources/prompts/sampling, no batch requests.
- In-memory only; no persistence, network service, authentication, or real identity behind scopes (scope strings are caller-asserted).
- Planner is rule-based keyword matching, not learned planning.
- Eval fixtures are fictional (12 tasks, 20 adversarial cases); they measure the mechanics (citation, refusal, permission blocking, injection handling, replay), not real-world answer quality.
