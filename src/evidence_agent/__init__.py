"""Deterministic evidence-agent core. No live LLM is used or claimed; a model interface is optional/pluggable."""
from .retrieval import EvidenceRecord, TfidfRetriever
from .tools import ToolRegistry, PermissionError_, ToolError
from .memory import ConsentMemory
from .planner import Planner
from .verifier import CitationVerifier
from .agent import EvidenceAgent, AgentResult
from .trace import TraceLog
from .config import load_config, validate_config
from .session import AgentSession, batch_answer
from .guard import detect_injection, is_instruction_like, screen_sentences
from .replay import (verify_chain, verify_replay, replay_requests,
                     summarize_trace, dumps_trace, loads_trace)
from .mcp_server import EvidenceMcpServer, build_evidence_tools
from .retrieval_eval import (RelevanceTriple, evaluate_retrieval,
                             evaluate_triples, hard_negatives,
                             ranking_metrics)
from .memory_oracle import (MemoryOracle, audit_memory, check_sequence,
                            poisoning_scenarios)
__all__=["EvidenceRecord","TfidfRetriever","ToolRegistry","PermissionError_","ToolError","ConsentMemory","Planner","CitationVerifier","EvidenceAgent","AgentResult","TraceLog","load_config","validate_config","AgentSession","batch_answer","detect_injection","is_instruction_like","screen_sentences","verify_chain","verify_replay","replay_requests","summarize_trace","dumps_trace","loads_trace","EvidenceMcpServer","build_evidence_tools","RelevanceTriple",
 "evaluate_retrieval","evaluate_triples","hard_negatives",
 "ranking_metrics","MemoryOracle","audit_memory","check_sequence",
 "poisoning_scenarios"]
__version__="0.2.0"
