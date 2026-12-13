# ADR 0001: One LLM client, legacy shims
Context: byte-identical `llm_client.py` in 3 folders; dashboards shelled out via cwd-fragile subprocess. Decision: single `agentic_system.llm.client`; legacy agent/dashboard/llm_client files become thin shims preserving CLIs/paths. Consequences: one place for free-enforcement/retries/stats; legacy commands unchanged.
