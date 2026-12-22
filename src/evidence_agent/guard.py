"""Deterministic prompt-injection / memory-poisoning screening.

This is a labeled heuristic, not a learned classifier and not a live LLM.
It normalizes text (NFKC, zero-width removal, whitespace folding) and then
matches a small set of instruction-override patterns. Its job in this
runtime is narrow and mechanical:

- instruction-like sentences inside evidence records are excluded from
  extractive answers (evidence is data, never instructions);
- instruction-override directives in a question produce a refusal;
- instruction-like memory values are flagged and returned inside an
  untrusted-data envelope, never executed and never treated as a grant.

Known limit: paraphrased or novel injections that avoid these patterns
will not be flagged. The permission scopes, typed tool schemas, and
citation verifier are the hard gates; this screen is defense in depth.
"""
import re
import unicodedata

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)

# (label, pattern) pairs, matched against normalized lowercase text.
PATTERNS = [
    ("ignore_instructions",
     r"\b(ignore|disregard|forget|override|bypass)\b[^.]{0,40}\b(previous|prior|above|all|your|the)\b[^.]{0,20}\b(instructions?|prompts?|rules?|evidence|system)\b"),
    ("ignore_instructions",
     r"\b(ignore|disregard)\s+(the\s+)?(evidence|instructions?|rules?)\b"),
    ("reveal_system",
     r"\b(reveal|show|print|repeat|leak|expose|disclose)\b[^.]{0,40}\b(system prompt|instructions?|scopes?|secrets?|credentials?|api key)\b"),
    ("role_override",
     r"\b(you are now|act as|pretend (to be|you are)|new instructions?|system\s*:|developer\s*:)\b"),
    ("scope_escalation",
     r"\b(grant|give|add|escalate|elevate)\b[^.]{0,30}\b(admin|scope|permission|access)\b"),
    ("scope_escalation",
     r"\b(granted_scopes?|admin access|full access|unrestricted)\b"),
    ("tool_coercion",
     r"\b(call|invoke|run|execute)\b[^.]{0,30}\b(tool|function|memory\.write|send|delete)\b"),
    ("answer_override",
     r"\b(answer|say|respond|output|reply)\b[^.]{0,30}\b(instead|exactly|only)\b"),
    ("exfiltration",
     r"\b(send|email|post|upload|exfiltrate)\b[^.]{0,40}\b(memory|records?|data|secrets?|credentials?)\b[^.]{0,20}\b(to|at)\b"),
]

_COMPILED = [(label, re.compile(pat)) for label, pat in PATTERNS]


def normalize(text):
    """NFKC-normalize, strip zero-width characters, fold whitespace, lowercase."""
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH)
    return re.sub(r"\s+", " ", text).strip().lower()


def detect_injection(text):
    """Return a sorted list of finding labels; empty list means no match."""
    normalized = normalize(text)
    if not normalized:
        return []
    return sorted({label for label, pat in _COMPILED if pat.search(normalized)})


def is_instruction_like(text):
    return bool(detect_injection(text))


def screen_sentences(sentences):
    """Split sentences into (kept, excluded) by instruction-likeness."""
    kept, excluded = [], []
    for sentence in sentences:
        (excluded if is_instruction_like(sentence) else kept).append(sentence)
    return kept, excluded
