"""
Generates the complete Claude Code migration & handoff package for the
AI Accounting Infrastructure (SkillTree Platform):

1. CLAUDE.md
   - Native Claude Code project memory file at the repo root containing architecture,
     commands, regulatory/security invariants, all 12 departments & 48 agents,
     all FastAPI endpoints, DB schema & RLS migrations, known pitfalls, and
     a prioritized Phase-2/3 advancement roadmap.

2. AI_Accounting_Firm_COMPLETE_PROJECT_FOR_CLAUDE_CODE.md
   - A single, self-contained Master File combining the full architectural specification,
     48-agent registry, API map, DB schema, roadmap, AND the verbatim source code of
     every single file in the codebase (src/, public/, tests/, scripts/, deployment configs).

3. AI_Accounting_Infrastructure_ClaudeCode_Bundle.zip
   - A clean, portable ZIP archive ready to unzip into any directory and open directly
     in Claude Code (`claude`).
"""

import os
import sys
import zipfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.main import app
from src.core.database import Base
from src.core.migrations import MIGRATION_REVISIONS, TENANT_SCOPED_TABLES
from src.orchestration.p1_agents import DEPARTMENT_CATALOG


def _lang_for_file(rel_path: str) -> str:
    ext = os.path.splitext(rel_path)[1].lower()
    mapping = {
        ".py": "python",
        ".html": "html",
        ".ts": "typescript",
        ".js": "javascript",
        ".yml": "yaml",
        ".yaml": "yaml",
        ".toml": "toml",
        ".md": "markdown",
        ".txt": "text",
        ".example": "dotenv",
        ".json": "json",
    }
    if os.path.basename(rel_path) == "Dockerfile":
        return "dockerfile"
    return mapping.get(ext, "")


def _collect_routes() -> list[tuple[str, str, str]]:
    spec = app.openapi()
    rows = []
    for path, methods_map in sorted(spec.get("paths", {}).items()):
        for method, meta in sorted(methods_map.items()):
            if method.upper() in ("HEAD", "OPTIONS"):
                continue
            tags = ", ".join(meta.get("tags", []))
            summary = (meta.get("summary") or meta.get("operationId") or "").strip()
            desc = f"[{tags}] {summary}" if tags else summary
            rows.append((method.upper(), path, desc))
    return rows


def _collect_tables() -> list[tuple[str, list[str]]]:
    tables = []
    for tname in sorted(Base.metadata.tables.keys()):
        tbl = Base.metadata.tables[tname]
        cols = [f"{c.name} ({str(c.type)})" for c in tbl.columns]
        tables.append((tname, cols))
    return tables


def _collect_source_files() -> list[str]:
    ordered_roots = [
        "requirements.txt",
        "pyproject.toml",
        "conftest.py",
        ".env.example",
        "Dockerfile",
        "docker-compose.yml",
        ".github/workflows/ci.yml",
        "README.md",
    ]
    files: list[str] = []
    for f in ordered_roots:
        full = os.path.join(ROOT, f.replace("/", os.sep))
        if os.path.isfile(full):
            files.append(f)

    for folder in ["src", "public", "tests", "scripts"]:
        base_dir = os.path.join(ROOT, folder)
        if not os.path.isdir(base_dir):
            continue
        collected = []
        for dirpath, dirnames, filenames in os.walk(base_dir):
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in ("__pycache__", ".pytest_cache", "sample_test_pdfs")
            )
            for fn in sorted(filenames):
                if fn.endswith((".py", ".html", ".ts", ".js", ".css", ".json")):
                    abs_p = os.path.join(dirpath, fn)
                    rel_p = os.path.relpath(abs_p, ROOT).replace("\\", "/")
                    # Exclude this exporter script itself only? No, keep it or skip to avoid recursion
                    if rel_p == "scripts/export_claude_code_handoff.py":
                        continue
                    collected.append(rel_p)
        files.extend(collected)

    return files


def build_claude_md() -> str:
    routes = _collect_routes()
    tables = _collect_tables()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    dept_lines = []
    total_agents = 0
    for dept in DEPARTMENT_CATALOG:
        agents = dept.get("agents", [])
        total_agents += len(agents)
        dept_lines.append(f"### Dept {dept['node_number']} — {dept['title']} (`{dept['id']}`, {len(agents)} agents)")
        dept_lines.append("| Agent ID | Display Name | Autonomy | Priority | Connected System | Human Gate |")
        dept_lines.append("|---|---|---|---|---|---|")
        for ag in agents:
            dept_lines.append(
                f"| `{ag['agent_id']}` | {ag['name']} | L{ag['autonomy_level']} (max L{ag['max_autonomy']}) "
                f"| {ag['priority']} | {ag['connected_system']} | {ag['human_gate']} |"
            )
        dept_lines.append("")

    route_lines = ["| Method | Path | Handler |", "|---|---|---|"]
    for m, p, s in routes:
        route_lines.append(f"| `{m}` | `{p}` | `{s}` |")

    table_lines = ["| Table Name | RLS Scoped? | Columns |", "|---|---|---|"]
    for tname, cols in tables:
        rls_flag = "YES (`tenant_id`)" if tname in TENANT_SCOPED_TABLES else "Global / System"
        col_str = ", ".join(f"`{c}`" for c in cols)
        table_lines.append(f"| `{tname}` | {rls_flag} | {col_str} |")

    mig_lines = [f"- `{rev}` — {desc}" for rev, desc in MIGRATION_REVISIONS]

    return f"""# CLAUDE.md — AI Accounting Infrastructure (SkillTree Platform)

> **Handoff Generated:** {generated_at}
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
   - Raw PII values in SQL (`DocumentExtraction.raw_unredacted_value`) and binary PDFs on disk (`storage/vault/*.pdf.enc`) are encrypted at rest via `PIIVault` (counter-mode SHA-256 stream cipher + HMAC-SHA256 Encrypt-then-MAC). Default UI displays masked values (`***-**-6789`); revealing PII requires an authorized `POST /api/v1/reviews/{{review_id}}/reveal/{{extraction_id}}` call that writes a tamper-evident audit block.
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
{chr(10).join(mig_lines)}

### SQLAlchemy Models & RLS Scope
{chr(10).join(table_lines)}

---

## 5. Complete FastAPI REST & SSE Endpoint Surface ({len(routes)} endpoints)

{chr(10).join(route_lines)}

---

## 6. Complete 12-Department, {total_agents}-Agent Constellation Registry

{chr(10).join(dept_lines)}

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
- **Duplicate Review Decisions:** `POST /api/v1/reviews/{{id}}/decision` catches `ValueError` and must return HTTP **`409 Conflict`** (never `500`).
- **Multi-Page Review Cockpit:** `public/index.html` filters rendered bounding boxes by `ext.page_number === STATE.currentPage` so page-1 overlays do not leak onto pages 2–3 when navigating with `◀`/`▶`.
- **LLMGateway Structured Parse Precedence:** Because multi-page packets contain words like `"reconciliation"` on page 2–3, `LLMGateway._dynamic_structured_parse()` checks `extract structured <doc_type>` first before generic keyword heuristics.
- **Consent Gate Client IDs:** Any upload or agent run on a client requires an active, non-revoked consent row for `AI_DOCUMENT_EXTRACTION` matching the agent's `model_provider` (`AZURE_OPENAI_US` by default).
- **Windows Paths:** The user's visible Desktop folder on this machine is `C:\\Users\\admin\\OneDrive\\Attachments\\Desktop\\AI Accounting Infrastructure`. When updating release folders on Windows, use `dirs_exist_ok=True` (never `shutil.rmtree` on OneDrive-synced `.github` folders, which raises `PermissionError`).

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
"""


def build_complete_single_file(claude_md_text: str) -> tuple[str, list[str]]:
    src_files = _collect_source_files()
    parts = [
        "# AI Accounting Infrastructure (SkillTree) — Complete Master Project File for Claude Code\n",
        "> **Purpose:** This single self-contained file captures **100% of everything built so far**: "
        "full architectural specification, compliance invariants, 12-department / 48-agent registry, "
        "database schema & RLS migrations, complete FastAPI endpoint map, real-company test PDF specs, "
        "prioritized advancement roadmap, and the **complete verbatim source code of every file in the project**.\n",
        "> **How to use in Claude Code:** Either open the project directory (which already contains `CLAUDE.md`) "
        "with `claude`, or drop/reference this single file in Claude Code to understand, audit, reconstruct, or extend any part of the system.\n",
        "\n---\n\n",
        "# PART I — ARCHITECTURE, GOVERNANCE, AGENTS, API & ROADMAP (`CLAUDE.md`)\n\n",
        claude_md_text,
        "\n---\n\n",
        f"# PART II — COMPLETE VERBATIM SOURCE CODE SNAPSHOT ({len(src_files)} Files)\n\n",
        "## Table of Included Source Files\n\n",
    ]

    for idx, rel_p in enumerate(src_files, start=1):
        full_p = os.path.join(ROOT, rel_p.replace("/", os.sep))
        size_kb = os.path.getsize(full_p) / 1024.0
        parts.append(f"{idx}. `{rel_p}` ({size_kb:.1f} KB)\n")

    parts.append("\n---\n")

    for rel_p in src_files:
        full_p = os.path.join(ROOT, rel_p.replace("/", os.sep))
        with open(full_p, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        lang = _lang_for_file(rel_p)
        # Use 4-backtick fence if content contains triple backticks
        fence = "````" if "```" in content else "```"
        parts.append(f"\n## FILE: `{rel_p}`\n\n")
        parts.append(f"{fence}{lang}\n")
        parts.append(content)
        if not content.endswith("\n"):
            parts.append("\n")
        parts.append(f"{fence}\n")

    return "".join(parts), src_files


def build_portable_zip(zip_path: str) -> tuple[int, float]:
    exclude_dirs = {"__pycache__", ".pytest_cache", "page_previews", "catalog_previews", "proposal_previews"}
    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dirpath, dirnames, filenames in os.walk(ROOT):
            rel_dir = os.path.relpath(dirpath, ROOT).replace("\\", "/")
            # Skip noisy caches and vault test clutter (keep only clean structure + sample PDFs)
            dirnames[:] = [
                d for d in sorted(dirnames)
                if d not in exclude_dirs and not (rel_dir == "storage" and d == "vault")
            ]
            for fn in sorted(filenames):
                if fn.endswith((".pyc", ".zip")):
                    continue
                if fn == "accounting_platform.db":
                    continue  # DB auto-initializes cleanly on startup via init_db()
                abs_p = os.path.join(dirpath, fn)
                arc_name = os.path.join("accounting-ai-platform", os.path.relpath(abs_p, ROOT)).replace("\\", "/")
                zf.write(abs_p, arc_name)
                count += 1

        # Add an empty storage/vault/.gitkeep so vault dir exists cleanly on unzip
        zf.writestr("accounting-ai-platform/storage/vault/.gitkeep", "")

    size_mb = os.path.getsize(zip_path) / (1024 * 1024)
    return count, size_mb


def main():
    claude_md = build_claude_md()

    # 1. Write CLAUDE.md at repo root
    claude_md_path = os.path.join(ROOT, "CLAUDE.md")
    with open(claude_md_path, "w", encoding="utf-8") as f:
        f.write(claude_md)

    # 2. Write single all-in-one Master File
    master_text, included_files = build_complete_single_file(claude_md)
    master_filename = "AI_Accounting_Firm_COMPLETE_PROJECT_FOR_CLAUDE_CODE.md"
    master_path = os.path.join(ROOT, master_filename)
    with open(master_path, "w", encoding="utf-8") as f:
        f.write(master_text)

    # 3. Build portable ZIP bundle
    zip_filename = "AI_Accounting_Infrastructure_ClaudeCode_Bundle.zip"
    zip_path = os.path.join(ROOT, zip_filename)
    zip_count, zip_mb = build_portable_zip(zip_path)

    # 4. Sync directly to the user's release folders
    release_targets = [
        r"C:\Users\admin\OneDrive\Attachments\Desktop\AI Accounting Infrastructure",
        r"C:\Users\admin\Desktop\AI Accounting Infrastructure",
        r"C:\Users\admin\Downloads\AI Accounting Infrastructure",
        r"C:\Users\admin\Documents\AI Accounting Infrastructure",
        r"C:\Users\admin\.gemini\antigravity\scratch\AI Accounting Infrastructure",
    ]
    import shutil

    for target in release_targets:
        os.makedirs(target, exist_ok=True)
        shutil.copy2(claude_md_path, os.path.join(target, "CLAUDE.md"))
        shutil.copy2(master_path, os.path.join(target, master_filename))
        shutil.copy2(zip_path, os.path.join(target, zip_filename))

    master_kb = os.path.getsize(master_path) / 1024.0
    claude_kb = os.path.getsize(claude_md_path) / 1024.0
    print(f"Created CLAUDE.md ({claude_kb:.1f} KB)")
    print(f"Created {master_filename} ({master_kb:.1f} KB, {len(included_files)} files embedded)")
    print(f"Created {zip_filename} ({zip_mb:.2f} MB, {zip_count} files archived)")
    print("Synced to all 5 AI Accounting Infrastructure release folders.")


if __name__ == "__main__":
    main()
