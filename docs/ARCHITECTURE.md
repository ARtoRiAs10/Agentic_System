# Architecture
See README mermaid diagram. Modules: `config` (pydantic, free-model gate) · `llm/catalog` (free filter + live fetch) · `llm/client` (transport-injected, retry/fallback/stats, mock) · `storage` (atomic JSON) · `observability` (JSON logs, redaction) · `prompts/*.txt` (versioned) · `agents/*` (PM/DQ/Launch + mock sources) · `benchmarks/` (scoring pure functions + runner) · `app.py` (showcase UI, in-process calls).
Trust boundaries: LLM output and tool results are untrusted; guardrails in code, bounded loops (MAX_REVISIONS, max_turns), human-held destructive fixes.
