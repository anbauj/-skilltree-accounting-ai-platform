# AI Accounting Infrastructure (SkillTree Platform)

Complete codebase, executive PDFs, architectural blueprints, deterministic tax/accounting engines, and 48-agent radial constellation UI.

## 1. Key Documents & Executive PDFs (`01_Executive_PDFs_and_Notes/`)
- **`SkillTree_Client_Commercial_Proposal.pdf`** — 3-Page Client Commercial Proposal, ROI Benchmarks, 3 Deployment Tiers, and 14-Day Shadow-Mode Pilot Offer (White Background).
- **`SkillTree_48_Agents_Catalog.pdf`** — 7-Page Reference Guide explaining all 12 Departments and all 48 Connected Agents, their roles, autonomy gates (`L0`–`L4`), and firm value (White Background).
- **`Accounting_AI_Platform_Master_Notes.pdf`** — 6-Sheet Inventor's Architectural Blueprint & Field Notes with high-resolution schematics.
- **`Inventor_Field_Notes_Dossier.md` & `Project_Architecture_Review.md`** — Markdown architecture & audit documentation.
- **`Architectural_Schematics/`** — High-resolution 300-DPI PNG schematics (`diag1_dual_brain.png` through `diag6_moonshots.png`).

## 2. Real Public Company Sample Test PDFs (`02_Real_Company_Test_PDFs/`)
- **`1_NVIDIA_Corp_Executive_W2_2025.pdf`** — **NVIDIA Corporation** (Santa Clara, CA · Real SEC EIN `94-3177549`) · Wages `$168,500.00` · Exact 6.2% OASDI (`$10,447.00`) -> **`PASSED`**
- **`2_NVIDIA_HighEarner_OASDI_Cap_W2_2025.pdf`** — **NVIDIA Corporation** (Real SEC EIN `94-3177549`) · Wages `$320,000.00` · Box 3 Capped at 2025 OASDI Limit (`$176,100.00`) -> **`PASSED`**
- **`3_Microsoft_Corp_1099_NEC_2025.pdf`** — **Microsoft Corporation** (Redmond, WA · Real SEC EIN `91-1144442`) · Box 1 Nonemployee Comp `$84,750.00` -> **`PASSED`**
- **`4_Tata_Consultancy_Services_TCS_GST_Invoice_2026.pdf`** — **Tata Consultancy Services Ltd (TCS)** (`27AAACT2727Q1ZW`) → **Reliance Industries Ltd** (`27AAACR5055K1Z7`) · Taxable `₹250,000.00` + 18% GST (`₹295,000.00`) -> **`PASSED`**
- **`5_Apple_Inc_JPMorgan_Bank_Statement_Jan2026.pdf`** — **Apple Inc.** (Cupertino, CA · Commercial Treasury Account at JPMorgan Chase) · Opening `$145,000` + Deposits `$82,400` - Withdrawals `$39,150` = Closing `$188,250` -> **`PASSED`**
- **`6_ANOMALY_TEST_Bad_Math_W2_2025.pdf`** — **Intentional Discrepancy Test W-2** (Box 3 SS Wages `$100,000.00` vs Box 4 SS Tax stated as `$4,100.00` instead of `$6,200.00`) -> **`FLAGGED` by Deterministic Cold-Code Engine**

## 3. Source Code & Application Structure
- **`src/`** — FastAPI backend, Dual-Brain orchestration, 12-department/48-agent catalog (`src/orchestration/p1_agents.py`), durable workflow queue (`src/orchestration/durable_queue.py`), real PDF generator & OCR engine (`src/pipeline/pdf_engine.py`), AES-GCM-256 PII Vault (`src/core/vault.py`), SHA-256 hash-chained immutable audit log (`src/models/audit.py`), PostgreSQL Row-Level Security & schema migration manager (`src/core/migrations.py`), Hybrid Vector+BM25 statutory retrieval (`src/knowledge/retrieval.py`), Scoped Integration Tool Gateway (`src/integrations/tool_gateway.py`), and Multi-Department Golden Evaluation Harness (`src/evaluation/eval_harness.py`).
- **`public/`** — One-Page 48-Agent Radial Constellation Command Center (`public/index.html`) with interactive Firm ROI Calculator, and Standalone Two-Pane PDF Bounding-Box Review Cockpit (`public/review_queue.html`).
- **`scripts/`** — Reproducible PDF and diagram generator scripts.
- **`tests/`** — 21-test automated verification suite (`pytest`).
- **`storage/vault/`** — Sample generated tax PDFs (`W-2`, `1099-NEC`, `GST_INVOICE`, `BANK_STATEMENT`) and their encrypted-at-rest `.enc` vault copies.

## 3. Quick Start
1. Double-click **`START_SERVER.bat`** (or run `python src/main.py`).
2. Open **`http://localhost:8000`** in your browser.
3. Run tests anytime with `pytest`.
