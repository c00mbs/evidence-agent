"""Deterministic evidence-agent core. No live LLM is used or claimed; a model interface is optional/pluggable."""
from .retrieval import EvidenceRecord, TfidfRetriever
from .tools import ToolRegistry, PermissionError_
from .memory import ConsentMemory
from .planner import Planner
from .verifier import CitationVerifier
from .agent import EvidenceAgent, AgentResult
from .trace import TraceLog
from .config import load_config, validate_config
from .session import AgentSession, batch_answer
__all__=["EvidenceRecord","TfidfRetriever","ToolRegistry","PermissionError_","ConsentMemory","Planner","CitationVerifier","EvidenceAgent","AgentResult","TraceLog","load_config","validate_config","AgentSession","batch_answer"]
__version__="0.1.0"
