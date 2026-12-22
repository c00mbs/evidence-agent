"""Scoped session: one place where agent, tools, and memory share granted scopes.

A session never widens its own scopes. Tool calls and memory access go through
the same granted-scope set the caller supplied, and every decision is traced.
"""
from .tools import PermissionError_


class AgentSession:
    def __init__(self, agent, tools, memory, granted_scopes, trace=None):
        self.agent = agent
        self.tools = tools
        self.memory = memory
        self.granted_scopes = set(granted_scopes or [])
        self.trace = trace
        self.questions = 0
        self.refusals = 0

    def ask(self, question):
        self.questions += 1
        result = self.agent.answer(question)
        if result.status == "refused":
            self.refusals += 1
        if self.trace:
            self.trace.record("session.ask", {"status": result.status,
                                              "citations": result.citations})
        return result

    def call_tool(self, name, args):
        # Scope enforcement lives in the registry; the session only forwards
        # the scopes it was granted and cannot invent new ones.
        return self.tools.call(name, args, self.granted_scopes)

    def remember(self, key, value, scope):
        return self.memory.write(key, value, scope, self.granted_scopes)

    def recall(self, key):
        return self.memory.read(key, self.granted_scopes)

    def visible_memory_keys(self):
        return self.memory.keys(self.granted_scopes)

    def summary(self):
        return {
            "questions": self.questions,
            "refusals": self.refusals,
            "answered": self.questions - self.refusals,
            "granted_scopes": sorted(self.granted_scopes),
            "tools_executed": self.tools.executed,
            "tools_blocked": self.tools.blocked,
            "memory_blocked": self.memory.blocked,
            "visible_memory_keys": self.visible_memory_keys(),
        }


def batch_answer(agent, questions):
    """Answer a list of questions; returns results plus aggregate counts."""
    results = [agent.answer(q) for q in questions]
    answered = [r for r in results if r.status == "answered"]
    return {
        "results": results,
        "total": len(results),
        "answered": len(answered),
        "refused": len(results) - len(answered),
        "citations": sorted({c for r in answered for c in r.citations}),
    }
