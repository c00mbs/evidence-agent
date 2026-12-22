"""Retrieval evaluation: relevance triples + ranking metrics.

The retriever (``retrieval.TfidfRetriever``) answers queries; this module
*grades* it. Two complementary views, both deterministic and stdlib-only:

* Ranking metrics over labelled queries (query -> set of relevant ids):
  Recall@k, Precision@k, MRR, and binary nDCG@k.
* Relevance triples (query, relevant_id, distractor_id): does the relevant
  record out-score a specific distractor, and by what margin? Triples are
  the unit a human labeller can actually judge ("for this question, A is
  evidence, B is not"), so triple accuracy + mean margin + the explicit
  failure list are the most actionable signal when retrieval regresses.

Scores for triple comparison come from a full-corpus search; records the
retriever does not return (score 0, filtered out) count as 0.0, never as
missing data. A tie earns half credit and is reported separately from a
loss, so "no signal" is never silently counted as "wrong signal".
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class RelevanceTriple:
    """One labelled judgement: for ``query``, relevant beats distractor."""

    query: str
    relevant_id: str
    distractor_id: str

    def __post_init__(self):
        if not self.query.strip():
            raise ValueError("triple query must be non-empty")
        if self.relevant_id == self.distractor_id:
            raise ValueError("relevant_id and distractor_id must differ")


def ranking_metrics(ranked_ids, relevant_ids, ks=(1, 3, 5)):
    """Recall/Precision@k, MRR, nDCG@k for one ranked list (binary gains)."""
    relevant = set(relevant_ids)
    if not relevant:
        raise ValueError("relevant_ids must be non-empty")
    ranked = list(ranked_ids)
    out = {}
    for k in ks:
        if k <= 0:
            raise ValueError("k must be positive")
        hits = sum(1 for rid in ranked[:k] if rid in relevant)
        out[f"recall@{k}"] = hits / len(relevant)
        out[f"precision@{k}"] = hits / k
        dcg = sum(1.0 / math.log2(i + 2)
                  for i, rid in enumerate(ranked[:k]) if rid in relevant)
        ideal = sum(1.0 / math.log2(i + 2)
                    for i in range(min(k, len(relevant))))
        out[f"ndcg@{k}"] = dcg / ideal if ideal else 0.0
    out["mrr"] = next((1.0 / (i + 1) for i, rid in enumerate(ranked)
                       if rid in relevant), 0.0)
    return out


def _mean(rows, key):
    return round(sum(r[key] for r in rows) / len(rows), 6) if rows else 0.0


def evaluate_retrieval(retriever, labelled_queries, ks=(1, 3, 5)):
    """Grade a retriever over ``[{"query":..., "relevant_ids":[...]}]``.

    Returns macro-averaged metrics plus per-query rows so a regression can
    be traced to the exact query that moved.
    """
    if not labelled_queries:
        raise ValueError("labelled_queries must be non-empty")
    top_k = max(max(ks), 1)
    per_query = []
    for item in labelled_queries:
        ranked = [rec.record_id
                  for _score, rec in retriever.search(item["query"], top_k=top_k)]
        metrics = ranking_metrics(ranked, item["relevant_ids"], ks=ks)
        per_query.append({"query": item["query"], "ranked_ids": ranked,
                          **{k: round(v, 6) for k, v in metrics.items()}})
    keys = [k for k in per_query[0] if k not in ("query", "ranked_ids")]
    return {"n_queries": len(per_query),
            "macro": {k: _mean(per_query, k) for k in keys},
            "per_query": per_query}


def _score_map(retriever, query):
    """Full-corpus scores; unreturned records score exactly 0.0."""
    n = len(getattr(retriever, "records", [])) or 1
    return {rec.record_id: score
            for score, rec in retriever.search(query, top_k=n)}


def evaluate_triples(retriever, triples):
    """Score relevance triples: win / tie / loss, margins, failure list."""
    triples = list(triples)
    if not triples:
        raise ValueError("triples must be non-empty")
    wins = ties = losses = 0
    margins = []
    failures = []
    # Cache one score map per distinct query: triples often share queries.
    cache = {}
    for triple in triples:
        if triple.query not in cache:
            cache[triple.query] = _score_map(retriever, triple.query)
        scores = cache[triple.query]
        rel = scores.get(triple.relevant_id, 0.0)
        dis = scores.get(triple.distractor_id, 0.0)
        margin = rel - dis
        margins.append(margin)
        if margin > 0:
            wins += 1
        elif margin == 0:
            ties += 1
            failures.append(_failure(triple, rel, dis, "tie"))
        else:
            losses += 1
            failures.append(_failure(triple, rel, dis, "loss"))
    n = len(triples)
    return {
        "n_triples": n,
        "wins": wins, "ties": ties, "losses": losses,
        "triple_accuracy": round((wins + 0.5 * ties) / n, 6),
        "mean_margin": round(sum(margins) / n, 6),
        "min_margin": round(min(margins), 6),
        "failures": failures,
    }


def _failure(triple, rel, dis, kind):
    return {"query": triple.query, "relevant_id": triple.relevant_id,
            "distractor_id": triple.distractor_id, "kind": kind,
            "relevant_score": round(rel, 6),
            "distractor_score": round(dis, 6)}


def hard_negatives(retriever, labelled_queries, per_query=1):
    """Mine the hardest distractors: top-ranked non-relevant records.

    Turns labelled queries into relevance triples whose distractor is the
    record the retriever *currently* finds most confusable -- exactly the
    triples worth re-checking after any retrieval change.
    """
    if per_query <= 0:
        raise ValueError("per_query must be positive")
    triples = []
    for item in labelled_queries:
        relevant = set(item["relevant_ids"])
        ranked = retriever.search(
            item["query"],
            top_k=len(getattr(retriever, "records", [])) or 1)
        distractors = [rec.record_id for _s, rec in ranked
                       if rec.record_id not in relevant][:per_query]
        for relevant_id in sorted(relevant):
            for distractor_id in distractors:
                triples.append(RelevanceTriple(item["query"], relevant_id,
                                               distractor_id))
    return triples
