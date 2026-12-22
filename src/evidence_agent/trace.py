"""Append-only trace log with a SHA-256 hash chain.

Records decisions, not private content by default. Verification and
replay live in ``replay.py``: ``verify()`` is the boolean chain check,
``verify_replay()`` adds the externally anchored head/count comparison
needed to detect tail truncation, and ``export_jsonl()`` /
``TraceLog.from_jsonl()`` round-trip the log for offline verification.

An optional ``clock`` callable supplies timestamps; the MCP server passes
a logical counter so recorded sessions replay byte-for-byte. The default
is wall-clock ``time.time``.
"""
import time

from .replay import (GENESIS_HASH, dumps_trace, event_hash, loads_trace,
                     summarize_trace, verify_chain, verify_replay)


class TraceLog:
    def __init__(self, clock=None):
        self._events = []
        self._clock = clock or time.time

    def record(self, kind, detail=None, timestamp=None):
        if not kind:
            raise ValueError("kind required")
        prev = self._events[-1]["hash"] if self._events else GENESIS_HASH
        event = {
            "seq": len(self._events) + 1,
            "timestamp": timestamp if timestamp is not None else self._clock(),
            "kind": kind,
            "detail": detail or {},
            "prev_hash": prev,
        }
        event["hash"] = event_hash(event)
        self._events.append(event)
        return dict(event)

    def events(self):
        return [dict(e) for e in self._events]

    def head_hash(self):
        return self._events[-1]["hash"] if self._events else GENESIS_HASH

    def verify(self):
        return verify_chain(self._events)["ok"]

    def verify_replay(self, expected_head=None, expected_count=None):
        return verify_replay(self._events, expected_head=expected_head,
                             expected_count=expected_count)

    def summary(self):
        return summarize_trace(self._events)

    def export_jsonl(self):
        return dumps_trace(self._events)

    @classmethod
    def from_jsonl(cls, text, clock=None):
        log = cls(clock=clock)
        log._events = loads_trace(text)
        return log
