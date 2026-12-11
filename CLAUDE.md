# CLAUDE.md — AI Accounting Infrastructure (SkillTree Platform)

> **Handoff Generated:** 2026-12-09 10:48 UTC
> **Stack:** Python 3.13 · FastAPI · SQLAlchemy 2.0 (SQLite dev / PostgreSQL 16 + RLS prod) · Pydantic v2 · ReportLab · pypdf · pypdfium2 · Vanilla JS/SVG Command Center
> **Test Suite Status:** 22 / 22 automated `pytest` tests passing (`pytest -v`)

---

## 1. Mission & Core Architectural Philosophy ("Dual-Brain" Infrastructure)

This repository implements **SkillTree**, a jurisdiction-neutral (**US + India**) AI Operating System for accounting, tax, bookkeeping, and advisory firms. It is engineered from the ground up around strict professional compliance standards (**AICPA, IRS Circular 230, IRC §7216, FTC Safeguards Rule, ICAI Standards, and India DPDP Act 2023**).

### Non-Negotiable Architectural Invariants (NEVER violate these when advancing the codebase)

1. **Dual-Brain Separation (Probabilistic AI vs. Deterministic Cold Code):**
   - **Probabilistic AI (`LLMGateway`)** is used *only* for OCR cleanup, classification, semantic mapping, and narrative drafting—never for tax math, statutory due dates, checksums, or final ledger posting.
   - **Deterministic Cold Code** owns *all* calculations and regulatory rules:
     - `src/pipeline/schemas/w2.py`: IRS EIN Campus Prefix validation (Pub 1635), 2025 Social Security OASDI wage cap (`$176,100.00`), 6.2% OASDI tax tie-out, and `IRC §3101(b)(2)` 1.45% + 0.9% Additional Medicare Tax above `$200,000`.
     - `src/pipeline/schemas/gst_invoice.py`: 15-character India GSTIN **Modulo-36 check-digit verification**, allowed GST tax slabs (`0%, 0.25%, 3%, 5%, 12%, 18%, 28%`), and intra-state (CGST=SGST, IGST=0) vs. inter-state (IGST only) enforcement.
     - `src/pipeline/schemas/form1099_nec.py` & `src/pipeline/schemas/bank_statement.py`: 1099-NEC backup withholding & bank balance equation (`Opening + Deposits - Withdrawals = Closing`).
     - `src/compliance/deadline_engine.py`: Pure statutory calendar for US (`1040, 1120-S, 1065, 1120, 1040-ES, 941, W-2, FBAR`) and India (`ITR, Sec 44AB Tax Audit, Advance Tax, full 12-month GSTR-1/3B, MCA ROC`) with Federal/Indian public holiday & weekend roll logic plus Fiscal Year-End (FYE) calculations.
2. **Fail-Closed Governance & Autonomy Ceilings (`src/core/policy_engine.py`):**
   - Every agent operates under Autonomy Levels **`L0`** (Shadow) through **`L4`** (Autonomous low-risk).
   - **Hard Regulatory Ceilings** prevent any agent from ever exceeding **L1 (Prepare sandbox / mandatory human gate)** for `TAX_RETURN_FILING`, `TAX_RETURN_SIGNING`, `FUND_RELEASE`, `TAX_CONCLUSION`, and `AUDIT_OPINION`, or exceeding **L3 (Approval before send/stage)** for `EXTERNAL_CLIENT_EMAIL` and `POST_TO_LEDGER`.
   - Every execution checks: (a) Agent Registry existence, (b) Instantaneous Kill Switch, (c) Monthly Spend Cap, (d) Hard Autonomy Ceiling, and (e) Active, non-expired, non-revoked **`IRC §7216` / `DPDP Act 2023`** client consent for the exact model provider.
3. **Zero-Trust PII Airlock & Encryption at Rest (`src/pipeline/redaction.py`, `src/core/vault.py`, `src/core/prompt_guard.py`):**
   - Before any document text enters `LLMGateway`, `PromptInjectionGuard` strips active HTML/script tags, flags instruction-hijacking patterns, and wraps untrusted text in `<untrusted_document_data>` XML boundaries.
   - `LayoutAwarePIIRedactor` orders regexes longest-first (`INDIAN_GSTIN` → `INDIAN_AADHAAR` → `SSN` → `EIN` → `INDIAN_PAN` → `US_PHONE` → context-gated `BANK_ACCOUNT`) to prevent overlapping token corruption, replacing raw PII with typed tokens (`[EIN_TOKEN_1]`, `[SSN_TOKEN_1]`, `[INDIAN_GSTIN_TOKEN_1]`, etc.).
   - Raw PII values in SQL (`DocumentExtraction.raw_unredacted_value`) and binary PDFs on disk (`storage/vault/*.pdf.enc`) are encrypted at rest via `PIIVault` (counter-mode SHA-256 stream cipher + HMAC-SHA256 Encrypt-then-MAC). Default UI displays masked values (`***-**-6789`); revealing PII requires an authorized `POST /api/v1/reviews/{review_id}/reveal/{extraction_id}` call that writes a tamper-evident audit block.
4. **Tamper-Evident Rolling SHA-256 Audit Chain (`src/models/audit.py`, `src/core/security.py`):**
   - `AuditLog` uses SQLAlchemy `before_update` and `before_delete` hooks to forbid mutations, and chains every row's `record_hash = SHA256(prev_hash || canonical_payload)`. Verifiable via `GET /api/v1/audit/verify`.
5. **Authoritative Statutory Knowledge & Anti-Hallucination (`src/knowledge/retrieval.py`):**
   - Hybrid **Vector-Cosine (trigram embeddings) + BM25 lexical fusion** sorted strictly by **Authority Hierarchy**: `STATUTE (1) > REGULATION (2) > OFFICIAL_GUIDANCE (3) > FIRM_SOP (4) > COMMENTARY (5)`.
   - Strict client-confidentiality isolation and explicit `NOT_FOUND` response when unsupported.
6. **Golden Evaluation Promotion Gate (`src/evaluation/eval_harness.py`):**
   - Agents start at L0/L1 and **cannot** be promoted by a Partner if `critical_failures > 0` on the firm's golden test set.

---

## 2. Quick Start & Essential Commands

```bash
# 1. Install dependencies (Python 3.13+)
pip install -r requirements.txt

# 2. Run the full 22-test verification & compliance suite
pytest -v

# 3. Start the live platform server (FastAPI + Radial Constellation UI on port 8000)
python src/main.py
# UI: http://localhost:8000/
# Standalone Review Queue: http://localhost:8000/review_queue.html
# OpenAPI / Swagger Docs: http://localhost:8000/docs

# 4. Regenerate artifacts & 3-page real-company test PDFs
python scripts/generate_real_company_test_pdfs.py
python scripts/generate_agent_catalog_pdf.py
python scripts/generate_client_proposal_pdf.py
python scripts/generate_inventor_diagrams.py
python scripts/generate_inventor_notes_pdf.py

# 5. Docker Compose (FastAPI + PostgreSQL 16 RLS + Redis 7)
docker compose up --build
```

### Environment Variables (`.env.example`)
- `DATABASE_URL` (default `sqlite:///./accounting_platform.db`; switch to `postgresql://...` to auto-enable native Postgres RLS policies on startup)
- `DEFAULT_JURISDICTION` (`US` or `IN`)
- `MOCK_LLM_MODE` (`true` for deterministic local structured parser; set `false` + `OPENAI_API_KEY` or `GEMINI_API_KEY` for live zero-retention LLM calls)
- `STRICT_AUTH` (`false` allows `X-Tenant-ID` dev header fallback; set `true` in prod to require HMAC-signed `Authorization: Bearer <token>`)
- `AUTH_SECRET_KEY`, `VAULT_SECRET_KEY`, `CORS_ORIGINS`

---

## 3. Repository Structure & File Inventory

```text
accounting-ai-platform/
├── CLAUDE.md                                 # This Claude Code memory & architecture guide
├── AI_Accounting_Firm_COMPLETE_PROJECT_FOR_CLAUDE_CODE.md  # Single all-in-one context + full codebase file
├── requirements.txt / pyproject.toml / conftest.py
├── Dockerfile / docker-compose.yml / .env.example / .github/workflows/ci.yml
├── public/
│   ├── index.html                            # Unified 1-Page Command Center: 48-Agent Radial SVG Constellation,
│   │                                         # Telemetry HUD, Two-Pane Multi-Page PDF Bounding-Box Review Cockpit,
│   │                                         # ROI Calculator, System Health/RLS, §7216 Consent Manager, Golden Eval
│   ├── review_queue.html                     # Standalone Dual-Pane Bounding-Box Review Queue Cockpit
│   └── sample_test_pdfs/                     # 6 authentic 3-page Real-Company PDF packets (NVIDIA, Microsoft, TCS, Apple, Anomaly)
├── src/
│   ├── main.py                               # FastAPI entrypoint, CORS, lifespan init_db(), static mount
│   ├── core/
│   │   ├── config.py                         # Settings & env config
│   │   ├── database.py                       # SQLAlchemy 2.0 engine + MigrationAndRLSManager startup hook
│   │   ├── auth.py                           # HMAC-SHA256 Bearer session tokens + RBAC (enforce_role)
│   │   ├── vault.py                          # Encrypt-then-MAC PIIVault (strings, dicts, binary .enc PDFs) + display masking
│   │   ├── security.py                       # Rolling SHA-256 audit logger, chain verifier, §7216/DPDP consent verifier
│   │   ├── policy_engine.py                  # Fail-closed PolicyEngine (kill switch, spend cap, hard ceilings, consent)
│   │   ├── prompt_guard.py                   # Indirect prompt-injection sanitizer & XML data boundary delimiter
│   │   ├── llm_gateway.py                    # Zero-retention LLM router (OpenAI/Gemini live adapters + local dynamic parser)
│   │   └── migrations.py                     # Versioned migrations (001-005) & PostgreSQL RLS DDL generator
│   ├── models/                               # SQLAlchemy ORM models (tenant, client, document, workflow, agent, audit, knowledge)
│   ├── pipeline/
│   │   ├── pdf_engine.py                     # ReportLab 3-page packet generator, .enc vault encryption, pypdf text extraction,
│   │   │                                     # pypdfium2 high-DPI PNG renderer, Gemini Vision / fallback scanned-PDF OCR
│   │   ├── redaction.py                      # LayoutAwarePIIRedactor (longest-match overlap resolution + typed token vault)
│   │   ├── pipeline_runner.py                # UnifiedExtractionPipeline tying redaction -> schema validation -> rehydration
│   │   └── schemas/                          # Deterministic validators: w2.py, form1099_nec.py, gst_invoice.py, bank_statement.py
│   ├── orchestration/
│   │   ├── p1_agents.py                      # Complete 12-department, 48-agent registry & live execution handlers
│   │   ├── activities.py                     # Discrete Temporal-style workflow activities (policy -> OCR -> classify -> redact -> extract -> validate)
│   │   ├── workflow_engine.py                # Resumable, idempotent DocumentIngestionWorkflow pausing at L1 human gate
│   │   └── durable_queue.py                  # Crash-recovery workflow resumer, retry runner, & SSE event ring buffer
│   ├── bookkeeping/
│   │   ├── categorizer.py                    # 3-layer transaction categorizer (firm rules -> historical patterns -> semantic)
│   │   └── reconciliation.py                 # Bank vs GL matcher generating staged adjusting entries (never auto-posted)
│   ├── compliance/
│   │   └── deadline_engine.py                # Deterministic US + India statutory deadline engine (holidays, weekends, FYE)
│   ├── knowledge/
│   │   └── retrieval.py                      # Hybrid Vector-Cosine + BM25 statutory retrieval with authority hierarchy
│   ├── integrations/
│   │   └── tool_gateway.py                   # Least-privilege ScopedIntegrationGateway (AGENT_TOOL_ALLOWLIST)
│   ├── evaluation/
│   │   └── eval_harness.py                   # Multi-department Golden Evaluation Suite & shadow-mode promotion gate
│   ├── contracts/
│   │   └── review_queue.ts                   # TypeScript interface contracts for Review Queue frontend migration
│   └── api/v1/                               # 9 FastAPI routers: documents, reviews, consents, audit, agents, compliance, knowledge, bookkeeping, dashboard
├── scripts/                                  # PDF generators (48-Agent Catalog, Client Proposal, Inventor Blueprint, 6 Real-Company Packets) & release packager
├── docs/                                     # Generated executive PDFs, 300-DPI architectural schematics, sample test PDFs
└── tests/                                    # 4 pytest suites (22 tests covering security, math, RLS, OCR, API RBAC, real PDF uploads)
```

---

## 4. Database Schema & Migrations

### Applied Schema Revisions (`schema_migrations`)
- `001_initial_core_schema` — Create core multi-tenant tables (tenants, users, clients, consents, documents)
- `002_encrypted_pii_vault` — Add Encrypt-then-MAC encrypted_raw_value column & binary .enc vault support
- `003_sha256_merkle_audit_chain` — Add prev_hash & record_hash columns with before_update/delete immutability hooks
- `004_48_agent_constellation` — Expand AgentRegistry with 12-department, 48-agent telemetry & budget caps
- `005_multi_tenant_rls_policies` — Enable Row-Level Security (RLS) tenant isolation policies on all 8 tenant tables

### SQLAlchemy Models & RLS Scope
| Table Name | RLS Scoped? | Columns |
|---|---|---|
| `agent_registry` | YES (`tenant_id`) | `agent_id (VARCHAR(100))`, `name (VARCHAR(255))`, `department (VARCHAR(100))`, `version (VARCHAR(50))`, `current_autonomy_level (INTEGER)`, `max_allowed_autonomy_level (INTEGER)`, `is_killed (BOOLEAN)`, `kill_reason (VARCHAR(512))`, `monthly_budget_usd (NUMERIC(10, 2))`, `current_spend_usd (NUMERIC(10, 2))`, `model_provider (VARCHAR(50))`, `model_name (VARCHAR(100))`, `config_metadata (JSON)`, `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |
| `audit_logs` | YES (`tenant_id`) | `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `actor_type (VARCHAR(50))`, `actor_id (VARCHAR(255))`, `action (VARCHAR(100))`, `resource_type (VARCHAR(50))`, `resource_id (VARCHAR(36))`, `payload (JSON)`, `prev_hash (VARCHAR(64))`, `record_hash (VARCHAR(64))`, `created_at (DATETIME)` |
| `clients` | YES (`tenant_id`) | `name (VARCHAR(255))`, `entity_type (VARCHAR(50))`, `tax_id_tokenized (VARCHAR(128))`, `is_active (BOOLEAN)`, `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |
| `consents` | YES (`tenant_id`) | `client_id (VARCHAR(36))`, `purpose (VARCHAR(100))`, `authorized_vendor (VARCHAR(100))`, `valid_from (DATETIME)`, `valid_until (DATETIME)`, `signed_by (VARCHAR(255))`, `is_revoked (BOOLEAN)`, `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |
| `document_extractions` | YES (`tenant_id`) | `document_id (VARCHAR(36))`, `field_name (VARCHAR(100))`, `extracted_value (VARCHAR(512))`, `encrypted_raw_value (VARCHAR(1024))`, `is_sensitive (BOOLEAN)`, `confidence (NUMERIC(5, 4))`, `page_number (INTEGER)`, `bounding_box (JSON)`, `validation_status (VARCHAR(50))`, `validation_notes (VARCHAR(512))`, `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |
| `documents` | YES (`tenant_id`) | `client_id (VARCHAR(36))`, `file_name (VARCHAR(255))`, `storage_path (VARCHAR(512))`, `canonical_filing_path (VARCHAR(512))`, `content_hash (VARCHAR(64))`, `mime_type (VARCHAR(100))`, `doc_type (VARCHAR(100))`, `confidence_score (NUMERIC(5, 4))`, `status (VARCHAR(50))`, `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |
| `knowledge_sources` | Global / System | `id (VARCHAR(64))`, `tenant_id (VARCHAR(36))`, `title (VARCHAR(255))`, `content (TEXT)`, `jurisdiction (VARCHAR(10))`, `authority_rank (INTEGER)`, `authority_label (VARCHAR(50))`, `citation_reference (VARCHAR(255))`, `version (VARCHAR(50))`, `effective_date (VARCHAR(20))`, `is_client_confidential (BOOLEAN)`, `client_id (VARCHAR(36))`, `created_at (DATETIME)` |
| `review_queue_items` | YES (`tenant_id`) | `document_id (VARCHAR(36))`, `workflow_id (VARCHAR(36))`, `status (VARCHAR(50))`, `reason (VARCHAR(255))`, `assigned_to (VARCHAR(255))`, `reviewer_notes (VARCHAR(1024))`, `reviewed_at (DATETIME)`, `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |
| `tenants` | Global / System | `id (VARCHAR(36))`, `name (VARCHAR(255))`, `jurisdiction (VARCHAR(10))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |
| `users` | Global / System | `email (VARCHAR(255))`, `full_name (VARCHAR(255))`, `role (VARCHAR(50))`, `is_active (BOOLEAN)`, `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |
| `workflow_executions` | YES (`tenant_id`) | `workflow_name (VARCHAR(100))`, `entity_id (VARCHAR(36))`, `status (VARCHAR(50))`, `current_step (VARCHAR(100))`, `state_data (JSON)`, `error_message (VARCHAR(1024))`, `id (VARCHAR(36))`, `tenant_id (VARCHAR(36))`, `created_at (DATETIME)`, `updated_at (DATETIME)` |

---

## 5. Complete FastAPI REST & SSE Endpoint Surface (39 endpoints)

| Method | Path | Handler |
|---|---|---|
| `GET` | `/api/v1/agents` | `[Agent Registry & Governance] List Agents` |
| `POST` | `/api/v1/agents` | `[Agent Registry & Governance] Register Or Update Agent` |
| `POST` | `/api/v1/agents/{agent_id}/kill` | `[Agent Registry & Governance] Activate Kill Switch` |
| `POST` | `/api/v1/agents/{agent_id}/promote` | `[Agent Registry & Governance] Promote Agent Autonomy` |
| `POST` | `/api/v1/agents/{agent_id}/revive` | `[Agent Registry & Governance] Revive Agent` |
| `GET` | `/api/v1/audit` | `[Audit Logs] List Audit Logs` |
| `GET` | `/api/v1/audit/verify` | `[Audit Logs] Verify Tenant Audit Chain` |
| `POST` | `/api/v1/bookkeeping/categorize` | `[Bookkeeping & Reconciliation] Batch Categorize` |
| `POST` | `/api/v1/bookkeeping/reconcile` | `[Bookkeeping & Reconciliation] Run Reconciliation` |
| `GET` | `/api/v1/compliance/calendar` | `[Compliance Calendar Engine] Get Compliance Calendar` |
| `GET` | `/api/v1/consents` | `[Consents (IRC §7216 / DPDP)] List All Tenant Consents` |
| `POST` | `/api/v1/consents` | `[Consents (IRC §7216 / DPDP)] Create Consent` |
| `GET` | `/api/v1/consents/client/{client_id}` | `[Consents (IRC §7216 / DPDP)] List Client Consents` |
| `POST` | `/api/v1/consents/{consent_id}/restore` | `[Consents (IRC §7216 / DPDP)] Restore Client Consent` |
| `POST` | `/api/v1/consents/{consent_id}/revoke` | `[Consents (IRC §7216 / DPDP)] Revoke Client Consent` |
| `POST` | `/api/v1/dashboard/auth/token` | `[Unified Radial Dashboard] Mint Role Session Token` |
| `POST` | `/api/v1/dashboard/clients` | `[Unified Radial Dashboard] Create Client With Consent` |
| `GET` | `/api/v1/dashboard/events` | `[Unified Radial Dashboard] Stream Dashboard Events` |
| `POST` | `/api/v1/dashboard/execute-agent` | `[Unified Radial Dashboard] Execute Catalog Agent` |
| `POST` | `/api/v1/dashboard/golden-eval` | `[Unified Radial Dashboard] Run Golden Evaluation Suite` |
| `GET` | `/api/v1/dashboard/integrations/{source_id}` | `[Unified Radial Dashboard] Get Integration Live Records` |
| `POST` | `/api/v1/dashboard/integrations/{source_id}/action` | `[Unified Radial Dashboard] Run Integration Gateway Action` |
| `GET` | `/api/v1/dashboard/overview` | `[Unified Radial Dashboard] Get Dashboard Overview` |
| `POST` | `/api/v1/dashboard/roi-calculator` | `[Unified Radial Dashboard] Calculate Firm Roi` |
| `GET` | `/api/v1/dashboard/system-health` | `[Unified Radial Dashboard] Get System Health And Spend Telemetry` |
| `POST` | `/api/v1/documents` | `[Documents] Create Document` |
| `POST` | `/api/v1/documents/upload` | `[Documents] Upload Real Document` |
| `GET` | `/api/v1/documents/{document_id}` | `[Documents] Get Document` |
| `GET` | `/api/v1/documents/{document_id}/page-image` | `[Documents] Render Document Page Image` |
| `GET` | `/api/v1/documents/{document_id}/pdf` | `[Documents] Download Document Pdf` |
| `POST` | `/api/v1/documents/{document_id}/process` | `[Documents] Process Document` |
| `POST` | `/api/v1/documents/{document_id}/process-async` | `[Documents] Process Document Async` |
| `GET` | `/api/v1/knowledge/corpus` | `[Authoritative Knowledge & Research] List Knowledge Corpus` |
| `POST` | `/api/v1/knowledge/research` | `[Authoritative Knowledge & Research] Conduct Research` |
| `GET` | `/api/v1/reviews` | `[Human Review Queue] List Review Queue` |
| `GET` | `/api/v1/reviews/{review_id}` | `[Human Review Queue] Get Review Detail` |
| `POST` | `/api/v1/reviews/{review_id}/decision` | `[Human Review Queue] Submit Decision` |
| `POST` | `/api/v1/reviews/{review_id}/reveal/{extraction_id}` | `[Human Review Queue] Reveal Sensitive Field` |
| `GET` | `/health` | `Health Check` |

---

## 6. Complete 12-Department, 48-Agent Constellation Registry

### Dept 01 — ONBOARDING (`ONBOARDING`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `ONBOARD_ENGAGEMENT_LETTER` | Letter sender | L3 (max L3) | P1 | DocuSign · §7216 | Partner approves before sending (L3) |
| `ONBOARD_KYC_COLLECTOR` | ID check collector | L1 (max L2) | P1 | OFAC · KYC Vault | Compliance Officer approves (L1) |
| `ONBOARD_SETUP_AGENT` | Client file setup | L2 (max L2) | P1 | TaxDome · S3 Vault | Reversible with undo (L2) |
| `ONBOARD_PRIOR_RETURN_IMPORTER` | Prior return parser | L1 (max L2) | P2 | Drake · ProConnect | Senior Preparer verifies carryforwards (L1) |

### Dept 02 — DOCUMENTS (`DOCUMENTS`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `DOC_MISSING_CHASER` | Receipt chaser | L3 (max L3) | P1 | Gmail · Portal | Staff approves outgoing reminder (L3) |
| `DOC_INTAKE_EXTRACTOR` | Statement collector | L1 (max L2) | P1 | PDF Engine · Vault | Reviewer confirms flagged fields in Review Queue (L1) |
| `DOC_FILING_NAMING` | Document filer | L2 (max L2) | P1 | Encrypted S3 Vault | Reversible internal action with undo (L2) |
| `DOC_DUPLICATE_DETECTOR` | Duplicate & hash guard | L2 (max L2) | P1 | Hash Registry | Flags superseded versions for reviewer (L2) |

### Dept 03 — DEADLINES (`DEADLINES`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `DEADLINE_ENGINE` | Filing date tracker | L2 (max L2) | P1 | Statutory Calendar | Partner reviews rule pack updates (L2) |
| `DEADLINE_REMINDER_MONTH` | Month-out reminder | L4 (max L4) | P1 | Slack · Email | Autonomous within internal reminder bounds (L4) |
| `DEADLINE_NOTICE_READER` | Notice reader | L1 (max L1) | P2 | IRS CP2000 · ITD | Preparer verifies notice deadline (L1) |
| `DEADLINE_EXTENSION_STAGER` | Extension drafter | L1 (max L1) | P2 | IRS MeF Sandbox | Hard L1 gate: Partner signs & transmits extension |

### Dept 04 — BOOKKEEPING (`BOOKKEEPING`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `BOOKKEEPING_CATEGORIZER` | Bank feed coder | L1 (max L2) | P1 | QuickBooks · Xero | Low-confidence items queued for bookkeeper (L1) |
| `BOOKKEEPING_RECONCILER` | Query flagger & reconciler | L1 (max L1) | P1 | Plaid · GL Stage | Bookkeeper approves staged journal entries before posting (L1) |
| `BOOKKEEPING_ANOMALY_SCANNER` | Duplicate & personal expense flagger | L1 (max L2) | P1 | QBO · Tally Prime | Bookkeeper reclassifies to Owner Draw / Ask Client (L1) |
| `BOOKKEEPING_MONTH_CLOSE` | Month-end close checklist | L1 (max L2) | P2 | Xero · Workpapers | Accounting Manager signs off trial balance (L1) |

### Dept 05 — TAX RETURNS (`TAX_RETURNS`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `TAX_RETURN_DRAFTER` | Return drafter | L1 (max L1) | P2 | 1040 · 1120-S · ITR | Hard L1 ceiling: Licensed CPA/CA reviews and signs |
| `TAX_PRIOR_YEAR_MATCHER` | Prior-year matcher | L1 (max L1) | P1 | 2024 vs 2025 Diff | Preparer reviews comparison workpaper (L1) |
| `TAX_REVIEW_ASSISTANT` | Review pack builder | L0 (max L1) | P2 | OASDI · GST Slabs | Tax Manager / Partner signs off (L0/L1) |
| `TAX_BASIS_TRACKER` | S-Corp & partner basis calculator | L1 (max L1) | P2 | Form 7203 · K-1 | Tax Partner approves basis schedule (L1) |

### Dept 06 — BILLING (`BILLING`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `BILLING_INVOICE_DRAFTER` | Invoice sender | L1 (max L3) | P2 | Stripe · QBO AR | Manager approves before sending to client (L1/L3) |
| `BILLING_COLLECTIONS` | Invoice chaser | L3 (max L3) | P2 | AR Aging · Email | Staff approves outgoing reminder (L3) |
| `BILLING_PAYMENT_MATCHER` | Payment matcher | L2 (max L2) | P2 | Stripe · Bank Feed | Reversible cash application receipt (L2) |
| `BILLING_SCOPE_CREEP_WATCHER` | Out-of-scope WIP detector | L1 (max L1) | P2 | Timesheets · SOW | Partner reviews change order before client discussion (L1) |

### Dept 07 — PRACTICE OPS (`PRACTICE_OPS`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `OPS_DAILY_DIGEST` | Job status tracker | L4 (max L4) | P1 | Workflow Engine | Autonomous internal digest (L4) |
| `OPS_CAPACITY_PLANNER` | Capacity planner | L0 (max L1) | P2 | Karbon · Resource | Ops Manager decides (L0) |
| `OPS_TIMESHEET_KEEPER` | Timesheet keeper | L1 (max L2) | P2 | Calendar · Logs | Staff member reviews & submits own timesheet (L1) |
| `OPS_BOTTLENECK_ESCALATOR` | SLA bottleneck monitor | L2 (max L4) | P2 | Review Queue SLA | Internal SLA ping only (L2/L4) |

### Dept 08 — KNOWLEDGE (`KNOWLEDGE`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `KNOWLEDGE_RESEARCH_ASSISTANT` | Statutory & SOP research | L0 (max L0) | P1 | Rank 1–4 Corpus | Professional verifies every conclusion (L0) |
| `KNOWLEDGE_MEMO_DRAFTER` | Tax research memo drafter | L1 (max L1) | P2 | Circular 230 · ICAI | Hard L1 gate: Tax Partner edits and signs memo |
| `KNOWLEDGE_SOP_COACH` | Firm SOP & checklist assistant | L0 (max L0) | P1 | Internal Wiki | Read-only guidance (L0) |
| `KNOWLEDGE_LAW_CHANGE_WATCHER` | Statutory law-change watcher | L0 (max L1) | P2 | IRS · CBDT · GSTN | Compliance Lead approves any rule pack update (L0) |

### Dept 09 — CLIENT COMMS (`CLIENT_COMMS`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `COMMS_INBOX_TRIAGE` | Inbox triage & router | L2 (max L2) | P1 | Gmail · M365 | Reversible routing; outgoing replies require L3 approval |
| `COMMS_STATUS_UPDATER` | Client status responder | L3 (max L3) | P2 | Client Portal | Staff approves outgoing email (L3) |
| `COMMS_QUERY_CONSOLIDATOR` | Open-questions batcher | L3 (max L3) | P2 | Portal · Slack | Account Manager approves consolidated digest (L3) |
| `COMMS_MEETING_BRIEF` | Client call & meeting briefer | L1 (max L1) | P2 | Calendar · CRM | Internal partner prep brief (L1) |

### Dept 10 — RISK & QC (`RISK_AND_QC`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `AI_USE_POLICY_MONITOR` | AI-use policy monitor | L2 (max L2) | P1 | PolicyEngine · Vault | Compliance Partner alerted on violations (L2) |
| `RISK_CONSENT_AUDITOR` | §7216 & DPDP consent auditor | L2 (max L2) | P1 | Consent Registry | Fails closed automatically on missing consent (L2) |
| `RISK_HASH_CHAIN_VERIFIER` | Merkle audit chain verifier | L4 (max L4) | P1 | Immutable Ledger | Autonomous verification & instant alert on mismatch (L4) |
| `RISK_WISP_EVIDENCE_EXPORTER` | FTC Safeguards & WISP exporter | L1 (max L1) | P2 | FTC Safeguards | Managing Partner reviews before external submission (L1) |

### Dept 11 — ADVISORY (`ADVISORY`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `ADVISORY_VARIANCE_ANALYST` | KPI & variance drafter | L1 (max L1) | P2 | QBO · Xero BI | Advisory Partner reviews before client delivery (L1) |
| `ADVISORY_CASHFLOW_FORECASTER` | 13-week cashflow modeler | L1 (max L1) | P2 | AR/AP + Payroll | vCFO Partner reviews scenario assumptions (L1) |
| `ADVISORY_SCORP_COMP_CHECKER` | S-Corp reasonable comp analyzer | L1 (max L1) | P2 | Form 1120-S · W-2 | Tax & Advisory Partner reviews with client (L1) |
| `ADVISORY_TAX_PROJECTION` | Quarterly estimated tax planner | L1 (max L1) | P2 | 1040-ES · Adv Tax | CPA/CA approves voucher before sending to client (L1) |

### Dept 12 — AUDIT SUPPORT (`AUDIT_SUPPORT`, 4 agents)
| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |
|---|---|---|---|---|---|
| `AUDIT_PBC_TIEOUT` | PBC & sample tie-out | L1 (max L1) | P2 | Workpaper Vault | Hard L1 ceiling: Audit Partner owns opinion |
| `AUDIT_SAMPLING_GENERATOR` | MUS & stratified sample selector | L1 (max L1) | P2 | AICPA AU-C 530 | Audit Senior & Partner approve materiality parameters (L1) |
| `AUDIT_CUTOFF_TESTER` | Period-end cutoff verifier | L1 (max L1) | P2 | GL · Bank · Ship | Audit Manager reviews exception schedule (L1) |
| `AUDIT_44AB_CLAUSE_CHECKER` | Form 3CD / disclosure tie-out | L1 (max L1) | P2 | ICAI 3CD · GAAP | Hard L1 ceiling: Signing CA/CPA certifies report |


---

## 7. Real-Company Multi-Page Test PDF Suite (`public/sample_test_pdfs/`)

Six 3-page binary `.pdf` packets with real public company identifiers are ready for end-to-end testing via `POST /api/v1/documents/upload` or the UI upload modal:
1. `1_NVIDIA_Corp_Executive_W2_2025.pdf` — NVIDIA Corp (EIN `94-3177549`), Box 1 `$168,500`, Box 4 `$10,447` (6.2%), Page 2 RSU/401(k) payroll bridge, Page 3 Copy C → **`PASSED`**
2. `2_NVIDIA_HighEarner_OASDI_Cap_W2_2025.pdf` — NVIDIA Corp High-Earner (`$320,000` Box 1, `$176,100` capped Box 3, `$10,918.20` Box 4, 0.9% Addl Medicare) → **`PASSED`**
3. `3_Microsoft_Corp_1099_NEC_2025.pdf` — Microsoft Corp (EIN `91-1144442`), Box 1 `$84,750`, Page 2 itemized 6-invoice AP ledger, Page 3 W-9 audit trail → **`PASSED`**
4. `4_Tata_Consultancy_Services_TCS_GST_Invoice_2026.pdf` — TCS (`27AAACT2727Q1ZW`) → Reliance Industries (`27AAACR5055K1Z7`), `₹250,000 + 18% GST = ₹295,000`, Page 2 5-line SAC schedule → **`PASSED`**
5. `5_Apple_Inc_JPMorgan_Bank_Statement_Jan2026.pdf` — Apple Inc. Treasury (`449018273645`), `$145,000 + $82,400 - $39,150 = $188,250`, Page 2 itemized transactions → **`PASSED`**
6. `6_ANOMALY_TEST_Bad_Math_W2_2025.pdf` — Intentional `$2,100` Box 4 under-withholding (`$4,100` vs `$6,200` on `$100,000` Box 3) → **`FLAGGED`**

---

## 8. Key Gotchas & Conventions for Claude Code

- **Deterministic test isolation:** `tests/test_review_remediations.py` creates a `TestClient(app)` directly against `accounting_platform.db` using the seeded tenant `firm-alpha-001` (`default_partner_token` from `/api/v1/dashboard/overview`). Always run `pytest -v` after any change and verify all 22+ tests stay green.
- **Duplicate Review Decisions:** `POST /api/v1/reviews/{id}/decision` catches `ValueError` and must return HTTP **`409 Conflict`** (never `500`).
- **Multi-Page Review Cockpit:** `public/index.html` filters rendered bounding boxes by `ext.page_number === STATE.currentPage` so page-1 overlays do not leak onto pages 2–3 when navigating with `◀`/`▶`.
- **LLMGateway Structured Parse Precedence:** Because multi-page packets contain words like `"reconciliation"` on page 2–3, `LLMGateway._dynamic_structured_parse()` checks `extract structured <doc_type>` first before generic keyword heuristics.
- **Consent Gate Client IDs:** Any upload or agent run on a client requires an active, non-revoked consent row for `AI_DOCUMENT_EXTRACTION` matching the agent's `model_provider` (`AZURE_OPENAI_US` by default).
- **Windows Paths:** The user's visible Desktop folder on this machine is `C:\Users\admin\OneDrive\Attachments\Desktop\AI Accounting Infrastructure`. When updating release folders on Windows, use `dirs_exist_ok=True` (never `shutil.rmtree` on OneDrive-synced `.github` folders, which raises `PermissionError`).

---

## 9. Prioritized Roadmap for Next Advancements in Claude Code

When the user asks to advance the platform, prioritize these high-leverage engineering upgrades:

1. **Live Production Database & Vector Search (PostgreSQL 16 + Alembic + `pgvector`):**
   - Replace lightweight `schema_migrations` table with Alembic migrations, wire `SET LOCAL app.current_tenant_id = :tid` inside `get_db()` session middleware, and swap trigram vectors in `src/knowledge/retrieval.py` for real `pgvector` HNSW dense + BM25 hybrid search.
2. **Real OAuth2 External Connectors (Replacing Mock Gateway Stubs in `src/integrations/tool_gateway.py`):**
   - QuickBooks Online & Xero OAuth2 (read bank feeds + push *staged* draft journal entries only).
   - Gmail API / Microsoft Graph M365 attachment watcher (auto-ingesting client PDFs into the encrypted `.enc` vault).
   - Tally Prime XML / Zoho Books connector for India GST firms.
   - Slack / Microsoft Teams interactive Block Kit approval webhooks for L1/L3 sign-offs.
3. **True Durable Distributed Orchestration (Temporal or Celery + Redis):**
   - Replace in-process `DurableWorkflowQueue` + FastAPI `BackgroundTasks` with real Temporal workflows (durable signals for human review gates) or Redis/Celery workers + Redis Pub/Sub backing `/api/v1/dashboard/events`.
4. **Live Multi-Provider Zero-Retention LLM Routing (`src/core/llm_gateway.py`):**
   - Add native **Anthropic Claude (Messages API with structured tool outputs / JSON schema)** alongside OpenAI & Gemini, with automatic fallback, vision OCR for messy multi-page scanned PDFs, and real token/cost reconciliation.
5. **Multi-Page Extraction & Bounding-Box Anchoring (Pages 2–3+):**
   - Extract real word-level bounding boxes from `pypdf` / `pdfplumber` / `pypdfium2` across *all* pages of multi-page packets (e.g., Page 2 itemized bank transactions, RSU vesting lines, SAC invoice tables, and AP disbursements) and add cross-page mathematical tie-out checks (e.g., sum of Page 2 AP rows == Page 1 1099-NEC Box 1).
6. **Statutory E-Filing Export Generators (L1 Draft Exports — Human Submits):**
   - Generate IRS MeF XML draft packets (1040 / 1120-S / W-2 / 1099-NEC) and India GSTN JSON (`GSTR-1`, `GSTR-2B` reconciliation delta report, `GSTR-3B`) ready for CPA/CA review and filing.
7. **Frontend Modularization & Multi-Firm Auth:**
   - Migrate `public/index.html` (~2,700 lines) into a modular React + TypeScript + Vite app reusing `src/contracts/review_queue.ts`, add real SSO/OIDC (Auth0/Okta/Google Workspace) + MFA, and add per-firm white-label theming.
8. **Production Cryptography & KMS:**
   - Upgrade `PIIVault` from stdlib stream+HMAC to `cryptography.hazmat` AES-256-GCM with AWS KMS / Azure Key Vault envelope encryption and automated key rotation.
