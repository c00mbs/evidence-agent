import re
class Planner:
    """Deterministic goal decomposition. No LLM: rules map goal cues to ordered, inspectable steps."""
    RULES=[(r"\b(compare|versus|vs|difference)\b",["retrieve evidence for each side","align comparable fields","cite each compared claim"]),
           (r"\b(how many|count|total|sum)\b",["retrieve evidence","extract cited numbers only","compute from cited numbers","cite the inputs"]),
           (r"\b(when|date|timeline)\b",["retrieve evidence","extract cited dates","order chronologically with citations"]),
           (r"\b(why|cause|reason)\b",["retrieve evidence","state association only unless evidence states a mechanism","cite each claim"])]
    def plan(self,goal):
        if not goal or not goal.strip(): raise ValueError("goal required")
        steps=["parse goal","retrieve evidence"]
        for pattern,extra in self.RULES:
            if re.search(pattern,goal.lower()):
                for s in extra:
                    if s not in steps: steps.append(s)
        steps += ["verify citations","answer or refuse if evidence is insufficient"]
        return [{"step":i+1,"action":s} for i,s in enumerate(steps)]
