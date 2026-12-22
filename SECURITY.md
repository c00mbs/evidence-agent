# Security

Report vulnerabilities privately to the repository owner via GitHub security advisories if enabled, otherwise open a minimal issue without exploit details. Do not include secrets, personal data, or production credentials in reports, issues, tests, or eval fixtures. This project uses fictional/synthetic data only in its examples and evaluation.

## Threat model (what the code does and does not defend)

- **No network service, credential handling, or external API calls** in the deterministic core. The MCP-style server speaks newline-delimited JSON-RPC over stdio only; whoever can write to its stdin is the client.
- **Scopes are authorization labels, not authentication.** Granted scopes are fixed by the operator at server startup and client input (`clientInfo`, `_meta`, tool arguments) cannot widen them, but nothing verifies client identity. Only expose the server to clients trusted with the granted scopes.
- **Evidence and memory are untrusted data.** Instruction-like evidence sentences are excluded from answers, fake citation tokens are stripped, and memory reads return a labeled untrusted-data envelope with injection findings. The screen is a deterministic pattern heuristic; novel paraphrases can evade the flag. The hard gates are permission scopes, typed tool schemas, and the citation verifier.
- **Trace integrity.** The hash-chained trace detects edited, reordered, inserted, or interior-deleted events. Tail truncation is detectable only against an externally anchored head hash/count (`trace.export` + `verify_replay`); anchor them somewhere the client cannot rewrite if truncation matters.
- **Trace contents** record decisions, argument names, and argument hashes — not raw argument values or memory contents — by default.
