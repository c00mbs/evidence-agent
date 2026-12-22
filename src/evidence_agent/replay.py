"""Replay verification for the hash-chained trace log.

Two distinct checks, deliberately kept separate:

1. ``verify_chain(events)`` -- structural replay of the chain itself:
   sequence contiguity from 1, genesis ``prev_hash``, ``prev_hash``
   linkage, and SHA-256 recomputation of every event. Any edited,
   reordered, inserted, or deleted interior event fails here, and the
   report names the first bad sequence number.

2. ``verify_replay(events, expected_head=..., expected_count=...)`` --
   the same chain check plus comparison against an externally anchored
   head hash / event count. This extra anchor is required to detect
   truncation or extension of the tail: a hash chain alone cannot prove
   nothing was removed from the end, and this module does not pretend
   otherwise.

``replay_requests`` is the behavioral counterpart: it re-executes a
recorded list of deterministic requests (for example MCP JSON-RPC
messages) against a fresh handler and compares every response to the
recorded one. Because the core is deterministic and stdlib-only, a
faithful replay must match exactly; any drift is reported per index.

Trace details record decisions and argument/result hashes, not private
content, so semantic re-execution from the trace alone is intentionally
not possible. Request replay is the supported re-execution path.
"""
import copy
import hashlib
import json

GENESIS_HASH = "0" * 64
_EVENT_FIELDS = {"seq", "timestamp", "kind", "detail", "prev_hash", "hash"}


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def hash_value(value):
    """SHA-256 of the canonical JSON encoding; used for args/result hashes."""
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def event_hash(event):
    body = {k: v for k, v in event.items() if k != "hash"}
    return hashlib.sha256(canonical_json(body).encode()).hexdigest()


def verify_chain(events):
    """Structurally replay a hash chain. Returns a detailed report dict."""
    errors = []
    if not isinstance(events, list):
        return {"ok": False, "checked": 0, "head_hash": None,
                "first_bad_seq": None, "errors": ["events must be a list"]}
    prev_hash = GENESIS_HASH
    prev_timestamp = None
    first_bad_seq = None

    def fail(seq, message):
        nonlocal first_bad_seq
        errors.append({"seq": seq, "error": message})
        if first_bad_seq is None:
            first_bad_seq = seq

    for index, event in enumerate(events):
        expected_seq = index + 1
        if not isinstance(event, dict):
            fail(expected_seq, "event is not an object")
            continue
        seq = event.get("seq")
        if set(event) != _EVENT_FIELDS:
            fail(seq if isinstance(seq, int) else expected_seq,
                 f"event fields {sorted(event)} != {sorted(_EVENT_FIELDS)}")
        if seq != expected_seq:
            fail(seq if isinstance(seq, int) else expected_seq,
                 f"seq {seq!r} != expected {expected_seq} (gap, reorder, or insert)")
        if not isinstance(event.get("kind"), str) or not event.get("kind"):
            fail(expected_seq, "kind must be a non-empty string")
        if not isinstance(event.get("detail"), dict):
            fail(expected_seq, "detail must be an object")
        timestamp = event.get("timestamp")
        if not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool):
            fail(expected_seq, "timestamp must be a number")
        elif prev_timestamp is not None and timestamp < prev_timestamp:
            fail(expected_seq, "timestamp moved backwards")
        else:
            prev_timestamp = timestamp
        if event.get("prev_hash") != prev_hash:
            fail(expected_seq, "prev_hash does not match previous event hash")
        try:
            recomputed = event_hash(event)
        except (TypeError, ValueError):
            recomputed = None
            fail(expected_seq, "event is not JSON-serializable")
        if recomputed is not None and event.get("hash") != recomputed:
            fail(expected_seq, "hash mismatch (event content was altered)")
        # Continue from the recorded hash so one tamper does not mask
        # independent later failures, while linkage errors still surface.
        prev_hash = event.get("hash") if isinstance(event.get("hash"), str) else prev_hash

    return {
        "ok": not errors,
        "checked": len(events),
        "head_hash": events[-1].get("hash") if events else GENESIS_HASH,
        "first_bad_seq": first_bad_seq,
        "errors": errors,
    }


def verify_replay(events, expected_head=None, expected_count=None):
    """Chain check plus optional externally anchored head/count comparison."""
    report = verify_chain(events)
    errors = list(report["errors"])
    if expected_count is not None and report["checked"] != expected_count:
        errors.append({"seq": None,
                       "error": f"event count {report['checked']} != expected "
                                f"{expected_count} (truncation or extension)"})
    if expected_head is not None and report["head_hash"] != expected_head:
        errors.append({"seq": None,
                       "error": "head hash != expected head "
                                "(truncation, extension, or alteration)"})
    report["errors"] = errors
    report["ok"] = not errors
    report["anchored"] = expected_head is not None or expected_count is not None
    return report


def summarize_trace(events):
    """Reconstruct the decision ledger from a verified trace."""
    kinds = {}
    for event in events:
        if isinstance(event, dict) and isinstance(event.get("kind"), str):
            kinds[event["kind"]] = kinds.get(event["kind"], 0) + 1
    return {
        "events": len(events),
        "kinds": dict(sorted(kinds.items())),
        "tools_executed": kinds.get("tool.call", 0),
        "tools_blocked": kinds.get("tool.blocked", 0),
        "memory_blocked": kinds.get("memory.blocked", 0),
        "refusals": kinds.get("refuse", 0),
        "head_hash": events[-1].get("hash") if events else GENESIS_HASH,
    }


def dumps_trace(events):
    """Serialize events as JSON Lines (one canonical JSON object per line)."""
    return "".join(canonical_json(event) + "\n" for event in events)


def loads_trace(text):
    """Parse JSON Lines back into events; raises ValueError on bad lines."""
    events = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
        if not isinstance(event, dict):
            raise ValueError(f"line {lineno}: event is not an object")
        events.append(event)
    return events


def replay_requests(handler_factory, requests, expected_responses):
    """Re-execute recorded requests on a fresh handler; compare responses.

    ``handler_factory()`` must return a callable taking one request and
    returning one response (or None for notifications). Comparison is
    exact deep equality on JSON values.
    """
    if len(requests) != len(expected_responses):
        raise ValueError("requests and expected_responses must have equal length")
    handler = handler_factory()
    mismatches = []
    for index, (request, expected) in enumerate(zip(requests, expected_responses)):
        actual = handler(copy.deepcopy(request))
        if actual != expected:
            mismatches.append({"index": index, "expected": expected, "actual": actual})
    return {
        "ok": not mismatches,
        "replayed": len(requests),
        "matched": len(requests) - len(mismatches),
        "mismatches": mismatches,
    }
