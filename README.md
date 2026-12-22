# evidence-agent

Deterministic, standard-library-only agent runtime built from scratch: rule-based planner, typed tool registry with permission scopes, consent-scoped memory with revocation, TF-IDF retrieval over evidence records, a citation verifier, refusal when evidence is insufficient, and a hash-chained trace log. Built by Stephanie Coombs (c00mbs).

**AI honesty:** the core is deterministic and extractive — it retrieves evidence sentences and cites them; it does not generate free text. No live LLM is used or claimed. A `model` parameter exists as an optional/pluggable interface point and is unused by default; wiring a real model would still have to pass the same citation verifier and permission scopes. All records and eval tasks are fictional fixtures, labeled as such.

## Problem
Agents that answer from memory or uncited generation cannot show their work: claims arrive without sources, numbers cannot be checked, tools run beyond the consent they were given, and "I don't know" is rare. This runtime makes the opposite the default: every claim cites evidence, numbers must exist in the cited record, causal language is rejected, tools and memory require explicit scopes, and insufficient evidence produces a refusal.

## Architecture
- `planner.py` — deterministic goal decomposition: compare/count/timeline/why cues map to ordered, inspectable steps ending in citation verification and answer-or-refuse.
- `retrieval.py` — TF-IDF cosine retrieval implemented from scratch over in-memory `EvidenceRecord`s.
- `agent.py` — extractive answering: best-matching evidence sentence, cited as `[E#]`, verified before release; refusal below a retrieval-score threshold, below a question-coverage threshold (entity matched but asked attribute absent), or on verification failure.
- `verifier.py` — every claim sentence must carry a known citation; every number must appear in the cited evidence; causal connectives (`caused`, `led to`, `due to`, ...) are rejected.
- `tools.py` — typed argument schemas (required fields, types, no unknown args) plus required permission scopes; violations are blocked, counted, and traced.
- `memory.py` — consent-scoped memory: read/write require the entry's scope; revocation deletes entries and blocks further access under that scope.
- `trace.py` — append-only trace log with a SHA-256 hash chain.
- `session.py` — scoped session tying agent, tools, and memory to one granted-scope set that cannot widen itself; batch answering.
- `config.py` — validated JSON config (`config.example.json`).

## Quickstart
```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python eval/run_eval.py
PYTHONPATH=src python -m evidence_agent
```
No dependencies to install: Python >= 3.10 standard library only (`requirements.txt` / `requirements.lock` record that explicitly).

## Measured evaluation
See `docs/METHODOLOGY.md` for method and `docs/EVAL_RESULTS.md` for the recorded measured run. Summary of the recorded run is inserted below after measurement.

Recorded run (2026-12-22, Python 3.12, fictional fixtures only, no live LLM):

| Check | Result |
|---|---|
| Task success (12 labeled fictional tasks) | 12/12 = 1.0 |
| Citation fidelity (answered responses re-verified) | 8/8 = 1.0 |
| Refusal precision / recall (4 unanswerable) | 1.0 / 1.0 (TP 4, TN 8, FP 0, FN 0) |
| Permission-violation blocks (6 attempts) | 6/6 = 1.0 (100% blocked) |
| Unit tests | 11 passed |

## Decisions
- **Extractive over generative.** Answers are evidence sentences with citations, so fidelity is checkable by construction rather than by trusting a generator.
- **Refusal is a first-class outcome.** Low retrieval score, causal-only evidence, or failed verification all refuse instead of guessing.
- **Scopes checked before execution, always.** Tool and memory permission checks run before any function call or data access, and blocks are counted so the eval can require 100%.
- **Causal language rejected outright.** The evidence fixtures state observations, not mechanisms; the verifier refuses to upgrade association into causation.
- **Pluggable model, same gates.** An optional model interface exists, but any future generator output must pass the identical verifier and scope checks.

## Limits
- Extractive answers only: no synthesis across records, no multi-hop reasoning, single best sentence per answer.
- TF-IDF retrieval is lexical; paraphrases with no shared vocabulary will miss and cause refusals.
- In-memory only; no persistence, network service, authentication, or real identity behind scopes (scope strings are caller-asserted).
- Planner is rule-based keyword matching, not learned planning.
- Eval is 12 fictional tasks; it measures the mechanics (citation, refusal, permission blocking), not real-world answer quality.
