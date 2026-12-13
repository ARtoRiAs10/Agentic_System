---
name: production-grade-repo
description: Scan any code repository, work out what kind of project it is (web app, backend API, AI/ML training, LLM/RAG/agent app, data science, big data or data engineering pipeline, CLI or library, mobile, infrastructure, or a mix), then audit it and upgrade it to production grade with a domain-specific plan covering security, reliability, testing, CI/CD, observability, documentation, and optional features such as payments, localization, UI polish and animation. Detects the domain from the repo's files and asks the user only when the answer is unclear or a decision is theirs. Make sure to use this skill whenever the user shares a repo, folder or GitHub link and says "production grade", "production ready", "make it professional", "improve quality", "harden", "audit", "scan this repo", "add features", "clean up", "refactor", "MLOps", "scale this pipeline", or asks for a prompt or plan for an agent to improve a project, even if they never name the project type or this skill.
---

# Production-Grade Repo Upgrade (domain-adaptive)

Take any repository from "works on my machine" to production grade. The repo's contents decide what "production grade" means: a Spark pipeline, a PyTorch training repo, a RAG chatbot and a Next.js app each need different things. Detect first, ask only what you cannot detect, then apply the universal baseline plus the matching domain modules.

## Operating principles

1. **Read before you change.** Never trust the README over the source. Never assume the stack.
2. **Detect, then confirm.** Infer the project type from files. State your inference and its evidence. Ask the user only about things the repo cannot answer (see "When to ask").
3. **Smallest safe change.** Improve what exists. Do not rewrite working code or swap the stack unless an audit finding justifies it, and say why.
4. **One phase at a time, with gates.** Do not start the next phase until the repo's own lint, type-check, tests and build or run commands pass (or you have recorded why they cannot).
5. **Reproducible and reversible.** Small conventional commits (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`), on a branch, never force-push, never rewrite history without explicit approval.
6. **Never invent APIs.** If unsure about a library, SDK, cloud service or payment provider, check official documentation. Do not guess field names or signatures.
7. **No secrets, no real data.** Never commit keys, tokens, credentials, personal data or proprietary datasets. Never print secrets in logs or reports.
8. **Honest reporting.** State what changed, what is untested, what is a guess, and what a human must do.
9. **Do not overclaim quality.** Machine-generated content (translations, labels, synthetic data, model outputs) is unreviewed until a qualified human reviews it. Mark it as such.

---

## Phase 0 - Discover and classify

### 0.1 Inventory
Run read-only commands first: directory tree (skip `node_modules`, `.git`, `venv`, build output), `git log --oneline | head -30`, file counts by extension, size of large files, presence of lockfiles, and the contents of the manifest files below.

### 0.2 Detection signals

| Signal in repo | Likely type |
|---|---|
| `package.json` with `next`, `react`, `vue`, `svelte`, `nuxt`, `astro`; `app/`, `pages/`, `components/` | **Web app (frontend or full-stack)** |
| `express`, `fastify`, `nest`, `fastapi`, `flask`, `django`, `gin`, `spring`, `rails`, route/controller folders, `openapi.yaml` | **Backend API / service** |
| `torch`, `tensorflow`, `jax`, `sklearn`, `xgboost`, `lightgbm`, `transformers`, `train.py`, `configs/*.yaml`, `checkpoints/`, `.ipynb` with training loops, `dvc.yaml`, `mlruns/` | **AI/ML (training, research or model serving)** |
| `openai`, `anthropic`, `langchain`, `llama-index`, `langgraph`, vector DB clients (`pinecone`, `chroma`, `qdrant`, `pgvector`, `faiss`), prompt files, `tools/`, agent loops | **LLM app / RAG / agent** |
| `pyspark`, `spark-submit`, `dbt`, `airflow`/`dags/`, `dagster`, `prefect`, `kafka`, `flink`, `beam`, `delta`, `iceberg`, `hudi`, `snowflake`, `bigquery`, `redshift`, `parquet`, `hive`, `trino`, `databricks` | **Big data / data engineering** |
| Mostly notebooks, CSVs, plotting libs, `pandas`, no service code | **Data science / analysis** |
| `setup.py`, `pyproject.toml` with packaging, `Cargo.toml` lib, `go.mod` lib, `bin/`, `argparse`/`click`/`cobra` | **Library or CLI** |
| `ios/`, `android/`, `pubspec.yaml`, `react-native`, `expo` | **Mobile** |
| `terraform/`, `*.tf`, `helm/`, `k8s/`, `ansible/`, `Dockerfile`, `.github/workflows` dominant | **Infrastructure / DevOps** |
| `platformio.ini`, `.ino`, `Makefile` with cross-compilers, HAL/driver code | **Embedded / systems** |
| `docs/`, `mkdocs.yml`, `docusaurus` only | **Documentation site** |

A repo can be several things (for example a Next.js front end with an ML inference service). List every detected type with evidence and mark one as primary.

### 0.3 Baseline run
Install dependencies using the repo's own tooling and run whatever exists: lint, format check, type check, tests, build, and for data or ML repos a small smoke run (tiny data slice, one epoch or one batch, one DAG task). Record exact commands, versions, pass/fail, and runtime. If something cannot run (missing credentials, GPU, cluster), record it rather than skipping silently.

### 0.4 When to ask the user
Ask a short batch of questions (maximum five, most important first, with sensible defaults offered) when any of these is unknown and changes the plan:

1. **Goal and stage:** prototype, internal tool, public launch, research reproducibility, or scaled production?
2. **Primary type** if detection is ambiguous or mixed.
3. **Scale and constraints:** expected users, data volume, latency or throughput targets, budget, cloud provider, compliance needs (PII, health, finance, children's data).
4. **Scope of changes:** audit only, fixes only, or fixes plus new features? Any areas that must not be touched?
5. **Feature add-ons wanted:** payments (and which provider and region), localization or multiple languages, UI redesign and animation, auth, admin, analytics.

If the user is unreachable, proceed with the stated defaults (audit plus safe fixes, no new paid dependencies, no feature add-ons), write the assumptions at the top of `AUDIT.md`, and continue.

### 0.5 Deliverable: `AUDIT.md`
Sections: detected type(s) with evidence; baseline results; findings tagged **P0** (security, data loss, broken), **P1** (reliability, correctness, major quality), **P2** (polish); each finding has file path, impact, suggested fix and effort (S/M/L); assumptions; questions for the user. Show it to the user and wait for approval before changing code, unless the user said to proceed.

---

## Phase 1 - Universal baseline (every repo)

**Secrets and hygiene**
- Search the working tree and git history for secrets (`gitleaks` or `trufflehog` if available, otherwise targeted `grep`). Committed `.env` files, keys and tokens are P0: untrack them, add to `.gitignore`, create `.env.example` with placeholders, and tell the user in plain words that already-committed secrets must be rotated because history still contains them. Offer `git filter-repo` or BFG but do not run history rewrites without approval.
- `.gitignore` covers build output, virtualenvs, caches, data, model weights, notebooks outputs where appropriate.
- Remove dead code, unused dependencies and large binary files from tracking (suggest Git LFS or DVC instead).

**Configuration**
- One typed, validated configuration entry point (zod, pydantic-settings, viper, etc.). Fail fast on missing or invalid config. Separate secrets from non-secret config. No hard-coded paths, URLs or credentials.

**Code quality**
- Formatter and linter appropriate to the language (Prettier and ESLint; Ruff and Black or Ruff format; golangci-lint; clippy and rustfmt; ktlint; etc.). Strict typing where feasible (`tsc --strict`, `mypy` or `pyright`, no untyped public APIs).
- `pre-commit` or Husky hooks running format, lint and secret scan.
- Pin dependencies with a lockfile. Run the ecosystem's vulnerability audit (`npm audit`, `pip-audit`, `cargo audit`, `govulncheck`, `trivy fs`). Add Dependabot or Renovate.

**Testing**
- Unit tests for core logic, integration tests for boundaries (DB, queue, API, filesystem), one smoke or end-to-end test of the main user path. Target meaningful coverage of critical paths, not a vanity percentage. Make tests deterministic (seeded randomness, frozen time, no network).

**CI/CD**
- CI on every pull request: install (cached), format check, lint, type check, tests, build, security scan. Required status checks and branch protection suggested to the user. CD only after CI is stable, with environments and approval gates for production.

**Containers and runtime (if the project is deployed)**
- Multi-stage minimal `Dockerfile`, non-root user, pinned base image digest or version, `.dockerignore`, health check, graceful shutdown, resource limits documented. Scan images with `trivy` or similar.

**Observability**
- Structured logs with request or job ids and redaction of sensitive fields. Metrics for the golden signals (latency, traffic, errors, saturation) or the domain equivalents below. Error tracking (Sentry or equivalent) and a health or readiness endpoint or job heartbeat. Define alerts only for actionable conditions.

**Documentation**
- README: what it is, quick start that actually works from a clean clone, configuration table, architecture diagram (Mermaid is fine), how to run tests, how to deploy, how to contribute. Add `CONTRIBUTING.md`, `SECURITY.md`, a license (ask the user which one; do not choose silently), and `CHANGELOG.md`. Document decisions as short ADRs when you make non-obvious choices.

**Exit gate:** the repo's full check suite passes from a clean checkout using only documented commands.

---

## Phase 2 - Domain modules (apply the ones detected)

Apply every module that matches the detected types. Skip the rest.

### Module A - Web app (frontend or full-stack)
- **Security:** security headers and a strict CSP, CSRF protection for cookie auth, server-side validation of every input, authorization checks on every mutation and resource read (derive the user from the session, never from client input), rate limiting, safe file upload handling, no secrets in client bundles.
- **Data layer:** indexes on foreign keys and hot queries, unique constraints where logic assumes uniqueness, transactions around multi-step writes, versioned migrations instead of schema push in production, fix N+1 queries.
- **Reliability:** error boundaries, not-found and global error pages, loading states, retries with backoff for external calls, health endpoint.
- **Performance:** Core Web Vitals targets (LCP under 2.5s, INP under 200ms, CLS under 0.1), image and font optimization, code splitting, caching with correct invalidation (never cache user-specific data across users), bundle analysis before and after.
- **Accessibility:** WCAG 2.2 AA, keyboard navigation, visible focus, aria labels, contrast, reduced motion. Add automated axe checks to e2e.
- **SEO and PWA** where relevant: metadata, sitemap, robots, social images, manifest.
- **Testing:** unit tests for business logic, Playwright or Cypress e2e for the main path, visual regression for key screens.

### Module B - Backend API / service
- Contract first: OpenAPI or schema as source of truth, request and response validation, consistent error format, pagination, idempotency keys for unsafe operations, API versioning.
- AuthN and AuthZ review (least privilege, token expiry and rotation, object-level authorization), rate limits, input size limits, timeouts on every outbound call, circuit breakers where useful.
- Database: migrations, connection pooling, indexes, transaction boundaries, soft-delete and retention rules, backup and restore tested once.
- Background work: queue with retries, dead-letter handling, idempotent consumers.
- Load test one critical path and record the baseline.

### Module C - AI/ML (training, research, model serving)
- **Reproducibility:** fixed seeds, recorded library versions (lockfile plus CUDA and driver notes), configuration files for every run (Hydra, YAML or similar), no magic constants in scripts, deterministic data splits saved to disk or hashed. Document hardware requirements and expected runtime.
- **Data and model versioning:** data and weights out of git; use DVC, Git LFS, or object storage with checksums. Record a dataset card (source, license, size, known biases, PII status) and a model card (intended use, metrics, limits, training data summary).
- **Experiment tracking:** MLflow, Weights and Biases or equivalent: parameters, metrics, artifacts, git commit, data version.
- **Pipeline structure:** separate data loading, feature or preprocessing, training, evaluation and inference into importable modules, with thin CLI entry points. Move notebook logic that matters into tested modules; keep notebooks for exploration and clear their outputs before commit.
- **Correctness checks:** guard against train/test leakage, verify label and shape assumptions, schema validation of inputs (Pandera, Great Expectations), unit tests on transforms and losses, a tiny-overfit test (model can memorize 10 examples), and a smoke test that runs one batch end to end in CI on CPU.
- **Evaluation:** fixed held-out set, metrics with confidence intervals or multiple seeds, slice-level metrics, a regression test that fails if a key metric drops past a threshold, error analysis notes.
- **Serving (if present):** model loaded once at startup, batch and timeout limits, input validation, versioned model artifact, warm-up, latency and throughput benchmark, GPU/CPU memory limits, canary or shadow deployment plan, rollback path.
- **Monitoring:** input drift, prediction drift and performance monitoring (Evidently or similar), alert thresholds, a retraining trigger policy.
- **Safety and responsibility:** license check of datasets and pretrained weights, PII handling, fairness checks where decisions affect people, clear limits in the model card.

### Module D - LLM app / RAG / agent
- **Prompts as code:** prompts in versioned files or templates, not scattered strings; each has an owner, purpose and test cases.
- **Evaluation first:** build a small golden set (inputs, expected behavior) and automated evals (exact match, rubric or LLM-as-judge with a fixed judge prompt, retrieval hit rate, faithfulness to context). Run them in CI on every prompt or model change. Track regressions.
- **Retrieval quality (RAG):** chunking strategy documented and tested, metadata filters, hybrid search where it helps, reranking, citation of sources, handling of "no relevant context" with an honest answer, index rebuild script and embedding version tracking.
- **Safety and security:** treat all retrieved text, tool output and user input as untrusted (prompt injection defenses, never let model output directly authorize actions), least-privilege tools, human confirmation for destructive or financial actions, output validation with schemas (structured output, JSON schema), PII redaction, content moderation where users are public, no secrets in prompts.
- **Reliability and cost:** timeouts, retries with backoff and jitter, fallbacks across models or providers, streaming, request-level token and cost accounting, caching of deterministic calls, rate limit handling, maximum loop and step limits for agents.
- **Observability:** tracing of every model call, tool call and retrieval (OpenTelemetry, Langfuse or similar) with redaction, latency and cost dashboards, user feedback capture.
- **Model pinning:** pin model identifiers and note deprecation dates; configuration, not code, selects the model.
- Check current provider documentation for parameters and limits; do not rely on memory.

### Module E - Big data / data engineering
- **Idempotency and replay:** every job can be re-run for a date range without duplicating or corrupting data (overwrite-by-partition, MERGE/upsert, or deterministic keys). Backfills are first-class and documented.
- **Data contracts and quality:** explicit schemas at boundaries, schema evolution policy, tests for not-null, uniqueness, accepted values, referential integrity and freshness (dbt tests, Great Expectations, Soda, Deequ). Bad records go to a quarantine location with a reason, not silently dropped.
- **Storage layout:** appropriate columnar formats (Parquet, ORC) or table formats (Delta, Iceberg, Hudi), sensible partitioning, avoid the small-files problem (compaction), retention and lifecycle rules, encryption at rest.
- **Performance:** inspect query plans, handle skew (salting, broadcast joins, AQE), right-size partitions, avoid collecting large data to the driver, avoid Python UDFs where native functions exist, cache deliberately, benchmark on a representative sample and record before and after.
- **Orchestration:** Airflow, Dagster, Prefect or equivalent with retries, timeouts, SLAs, sensors with limits, alerts on failure and on late or missing data, clear task ownership, no business logic inside DAG definition files (keep it importable and testable).
- **Streaming (if present):** checkpointing, watermarks and late-data policy, delivery semantics stated honestly (at-least-once with idempotent sinks versus exactly-once where truly supported), consumer lag monitoring, dead-letter topics, schema registry.
- **Testing:** unit tests on transformation functions with tiny fixtures, a local or containerized integration run of the whole pipeline on sample data, data-diff or row-count reconciliation between layers.
- **Governance:** lineage (OpenLineage or catalog), PII classification and masking, access controls, cost monitoring (query and cluster spend), runbook for the top five failure modes.

### Module F - Data science / analysis
- Make the analysis rerunnable end to end from raw data with one command (Makefile or task runner). Move reusable logic from notebooks into a package with tests. Pin the environment. Record data sources and extraction dates. Clear notebook outputs and strip secrets. Validate assumptions with explicit checks. Separate exploration from final reporting.

### Module G - Library or CLI
- Public API surface documented and typed, semantic versioning, deprecation policy, changelog, minimal dependencies, cross-version test matrix in CI, packaging metadata verified (build and install in a clean environment), examples that are tested, helpful error messages, `--help` quality, exit codes, signed or provenance-attested releases where the ecosystem supports it.

### Module H - Mobile
- Secure storage for tokens, certificate pinning where justified, permission minimization, crash reporting, offline and poor-network behavior, accessibility labels and dynamic type, build reproducibility, release signing handled outside the repo, staged rollout plan.

### Module I - Infrastructure / DevOps
- Infrastructure as code with remote, locked state, modules with pinned versions, `plan` reviewed in CI, policy checks (`tfsec`, `checkov`, OPA), least-privilege IAM, no static cloud keys (use OIDC), tagging and cost allocation, drift detection, documented disaster recovery with a tested restore.

### Module J - Embedded / systems
- Static analysis (`clang-tidy`, `cppcheck`, `clippy`), sanitizer builds, unit tests runnable on host with hardware abstraction mocked, hardware-in-the-loop test notes, watchdog and fault handling review, reproducible toolchain container, memory and timing budgets recorded.

---

## Phase 3 - Optional feature add-ons (only if the user wants them)

Do not add features the user did not ask for. When asked, use these playbooks.

### Payments
- **Ask first:** provider and region. For India and INR, Razorpay is a common choice; for global cards, Stripe or others may fit better. Do not choose silently.
- **Rules for any provider:** amounts as integers in the smallest currency unit; server creates the order or subscription for the authenticated user; client success callbacks are never proof of payment; **verify webhook signatures on the raw request body** with a constant-time comparison; make webhook handling **idempotent** by storing event ids with a unique constraint; grant or revoke entitlements only from verified webhook state; handle failure, retry, cancel, refund and dispute events; store minimal payment data (never card numbers); log without secrets; keep test and live keys strictly separate; tests with fixture payloads for each event.
- **Razorpay specifics:** use the official SDK; orders verified with HMAC SHA256 of `order_id|payment_id`, subscriptions with `payment_id|subscription_id`, both keyed with the key secret; webhook signature in `X-Razorpay-Signature` verified with the webhook secret; common events include `payment.captured`, `payment.failed`, `order.paid`, `subscription.activated`, `subscription.charged`, `subscription.halted`, `subscription.cancelled`, `refund.processed`. Confirm field names against current Razorpay documentation before coding.
- **Product pieces:** plan definitions in one config file, billing page (plan, next charge, history, receipts, cancel, resume), failed-payment banner, entitlement helper enforced server-side, legal pages required for merchant onboarding (privacy, terms, refund and cancellation, contact).

### Localization and multi-language content
- Ask which languages, and whether this means UI translation, learning or product content, or both.
- UI: an i18n library suited to the framework, locale routing, language switcher, `Intl` formatting for numbers, dates and currency, RTL support with logical CSS properties, correct fonts per script, no text overflow.
- Content: store as validated data files (not one giant seed script), an idempotent loader, automated validators (missing fields, wrong script, duplicates), and a review workflow. Mark machine-drafted content as **draft or beta** until a native speaker reviews it, especially for lower-resource languages. Provide a "report a mistake" path. Document which languages lack good text-to-speech or font support.

### UI polish and animation (web and mobile)
- Design tokens (color, type, spacing, radius, elevation, motion) with light and dark themes; a small consistent primitive component set; one icon set; documented in a short design-system doc.
- **Framer Motion (React) rules:** use `LazyMotion` and the `m` component to limit bundle size; animate only `transform` and `opacity` (use `layout` or `layoutId` for size changes); honor `prefers-reduced-motion` globally with `MotionConfig`; interactions 100-200ms, transitions 250-400ms, nothing decorative over about 600ms; no infinite loops in task-critical screens; keep server components server-side and wrap only animated leaves as client components; confirm library compatibility with the installed React and framework versions; verify no CLS regression and INP stays under 200ms.
- Apply motion where it explains state: page and route transitions, list reordering, success and error feedback, progress, onboarding. Provide before and after screenshots and performance numbers.

### Other add-ons
Authentication and roles, admin dashboards, email, analytics events, notifications, search, referral or loyalty systems, exports and account deletion. For each: schema change with migration, validated input, authorization check, unit test, one end-to-end path, observability, and documentation.

---

## Phase 4 - Release readiness checklist

- [ ] All P0 and P1 findings closed; P2 ticketed
- [ ] Secrets rotated and removed from tracking; `.env.example` complete
- [ ] CI green on the default branch; branch protection recommended
- [ ] Clean-clone setup works using only the README
- [ ] Domain gates met (examples: web Core Web Vitals and axe clean; API load test baseline; ML smoke run and metric regression test; LLM eval suite passing; data pipeline backfill and quality tests passing)
- [ ] Monitoring, alerting and an on-call or owner defined
- [ ] Backup and restore (or reprocess) procedure documented and tried once
- [ ] Rollback plan documented
- [ ] Licenses and third-party terms checked (code, datasets, model weights, fonts, assets)
- [ ] Legal and compliance pages or notes where applicable
- [ ] `README.md`, `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md` current

## Report format (end of every phase)

```
Phase N complete
Detected:    <types and evidence>
Changed:     <bullets>
Not tested:  <bullets>
Assumptions: <bullets>
Needs human: <keys to rotate, dashboards, reviews, decisions>
Gates:       lint <ok|n/a|fail> | types <..> | tests <..> | build/run <..>
Next:        <proposed next phase and any question>
```

## Worked example (for calibration only)

For a Duolingo-style Next.js 14 + Drizzle + Clerk + Stripe app that has a committed `.env`: detect **Web app** (primary) with a payments feature; run Module A; treat `.env` as P0; if the user wants Razorpay, apply the Payments add-on and replace Stripe; if they want many course languages, apply Localization; if they want a premium feel, apply UI polish. For a PySpark and Airflow repo, Module E replaces Module A and none of the web guidance applies.

## Things this skill must not do

- Do not assume the project type; show the evidence or ask.
- Do not commit secrets, real user data, datasets or model weights.
- Do not rewrite git history, force-push, or delete data without explicit approval.
- Do not grant paid entitlements from a client callback.
- Do not mark machine-generated content as reviewed.
- Do not disable lint, type or test rules just to make a gate pass.
- Do not add features, dependencies, cloud spend or licenses the user did not approve.
- Do not skip the report, even when a phase is small.

---

## Addendum (appended 2026-12-13, from the Agentic_System upgrade — new features only; everything above is unchanged)

Lessons learned the hard way on this repo, now mandatory for future runs:

1. **Verify the "free" model still exists (catalog churn).** The old default
   `meta-llama/llama-3.3-70b-instruct:free` had silently expired from
   OpenRouter's free catalog. Always: (a) default to the `openrouter/free`
   router, (b) provide `scripts/check_free_models.py` hitting the live
   `/models` endpoint and filtering zero pricing, (c) enforce free-only in
   code (`assert_free_model`: `:free` suffix or router), in BOTH the client
   and the typed config — never trust an env var.
2. **Empty-string model bug:** `model or default` silently converts `""` into
   the default instead of rejecting it. Use `model if model is not None else
   env_default` at validation boundaries, and test the empty case.
3. **Mock mode must be schema-aware.** A prose mock breaks every JSON-parsing
   caller silently (stall detection, review loops become untestable). Mocks
   must return valid shapes for the prompt's requested schema, be
   deterministic, and still be clearly labelled `[MOCK]`. Fail-safe rule:
   unparseable reviewer output must NOT silently approve — reject→revise→block.
4. **TDD + BDD + properties are part of "production grade" for LLM apps.**
   - TDD: unit/integration tests with a scripted fake transport (retry on
     429/5xx/transport-error, fallback chain, fail-fast on 400, stats, tool
     loop, max-turns, key-redaction in errors) — no network, no keys in CI.
   - BDD: Gherkin features (`tests/features/*.feature`) via pytest-bdd for
     user-visible behaviour: free-model policy, guardrail matrix, PM
     init/tick/stall-replan, launch happy/reject/resume, benchmark gates.
     Watch: `scenarios("features/x.feature")` paths and `target_fixture=`
     (not `target=`) in installed pytest-bdd versions.
   - Properties (hypothesis): prove invariants for ALL inputs — guardrail
     never auto-applies an unlisted fix_type; free-check ≡ suffix-or-router;
     atomic storage round-trips any JSON. Never combine `@given` with
     function-scoped fixtures without suppressing the health check.
5. **Benchmarks need three tiers:** deterministic exact cases (guardrail
   matrix, detectors), LLM golden cases with pure-function scorers
   (JSON validity/keys/enum/count, contains, regex), and agent-integration
   runs in temp dirs, (bounded loops, guardrail invariant). Gates differ by
   mode: mock ≥0.9 in CI; live free models ≥0.5 (rate limits + JSON variance
   are real). Record latency p50/p95, tokens, cost (must read $0), and
   stats per model; baseline changes require before/after reports.
6. **Deduplicate aggressively but keep shims.** Byte-identical clients in N
   folders → one package; legacy CLIs become thin shims preserving paths and
   commands. Dashboards calling `subprocess python agent.py` are cwd-fragile —
   call agent APIs in-process.
7. **Lint debt is created at write time.** Compact one-liners (`a; b`,
   `if x: return`) and >110-char lines fail ruff everywhere. Run
   `ruff format` + `ruff check` per file as you go; fix B017 (blind
   `Exception`) with the specific exception; do not disable rules to pass.
8. **State hygiene:** atomic tmp+fsync+`os.replace` writes, gitignore runtime
   state, untrack previously-committed state files (`git rm --cached`, keep
   examples), `.env.example` always, secret-grep in CI (exclude the example
   file by pattern, not by disabling the scan).
9. **Gate honesty:** report live-benchmark results separately from mock/CI
   results; free-tier live runs are flaky by provider design — say so, and
   keep the offline gate strict instead of lowering it to match.
10. **Headers are latin-1.** A non-ASCII character (em-dash) in an `X-Title`
    header crashes `requests` before any request is sent — and the mock can
    never catch it. Keep all header values ASCII, add a latin-1-encodability
    test, and always run one small LIVE smoke (free tier) in addition to the
    offline suite; report its pass rate separately and honestly.
