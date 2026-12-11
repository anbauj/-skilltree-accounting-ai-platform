"""
Packages the complete AI Accounting Infrastructure release folder
with all executive PDFs, architectural blueprints, source code, frontend UI,
encrypted vault samples, deployment configs, and test suites.
"""

import os
import shutil

SRC_ROOT = r"C:\Users\admin\.gemini\antigravity\scratch\accounting-ai-platform"
BRAIN_DIR = r"C:\Users\admin\.gemini\antigravity\brain\0476e146-6bad-41c6-94fd-8cc947823334"

TARGETS = [
    r"C:\Users\admin\OneDrive\Attachments\Desktop\AI Accounting Infrastructure",
    r"C:\Users\admin\Desktop\AI Accounting Infrastructure",
    r"C:\Users\admin\Downloads\AI Accounting Infrastructure",
    r"C:\Users\admin\Documents\AI Accounting Infrastructure",
    r"C:\Users\admin\.gemini\antigravity\scratch\AI Accounting Infrastructure",
]

MASTER_README = """# AI Accounting Infrastructure (SkillTree Platform)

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
"""


def package_all():
    ignore_fn = shutil.ignore_patterns(
        "__pycache__", "*.pyc", ".pytest_cache", "catalog_previews", "page_previews", "proposal_previews"
    )

    for dst in TARGETS:
        os.makedirs(dst, exist_ok=True)

        # 1. 01_Executive_PDFs_and_Notes
        exec_dir = os.path.join(dst, "01_Executive_PDFs_and_Notes")
        os.makedirs(exec_dir, exist_ok=True)

        for pdf in [
            "SkillTree_Client_Commercial_Proposal.pdf",
            "SkillTree_48_Agents_Catalog.pdf",
            "Accounting_AI_Platform_Master_Notes.pdf",
        ]:
            p_src = os.path.join(SRC_ROOT, "docs", pdf)
            if os.path.exists(p_src):
                shutil.copy2(p_src, os.path.join(exec_dir, pdf))

        md_map = {
            "master_notes.md": "Inventor_Field_Notes_Dossier.md",
            "project_review.md": "Project_Architecture_Review.md",
        }
        for src_md, dst_md in md_map.items():
            m_path = os.path.join(BRAIN_DIR, src_md)
            if os.path.exists(m_path):
                shutil.copy2(m_path, os.path.join(exec_dir, dst_md))

        fig_src = os.path.join(SRC_ROOT, "docs", "figures")
        if os.path.exists(fig_src):
            shutil.copytree(fig_src, os.path.join(exec_dir, "Architectural_Schematics"), ignore=ignore_fn, dirs_exist_ok=True)

        # 1b. 02_Real_Company_Test_PDFs
        samples_src = os.path.join(SRC_ROOT, "public", "sample_test_pdfs")
        if os.path.exists(samples_src):
            shutil.copytree(samples_src, os.path.join(dst, "02_Real_Company_Test_PDFs"), ignore=ignore_fn, dirs_exist_ok=True)

        # 2. Core code & asset directories
        for folder in ["src", "public", "scripts", "tests", "docs", "storage", ".github"]:
            f_src = os.path.join(SRC_ROOT, folder)
            if os.path.exists(f_src):
                shutil.copytree(f_src, os.path.join(dst, folder), ignore=ignore_fn, dirs_exist_ok=True)

        # 3. Root config & deployment files
        for rf in [
            "CLAUDE.md",
            "AI_Accounting_Firm_COMPLETE_PROJECT_FOR_CLAUDE_CODE.md",
            "AI_Accounting_Infrastructure_ClaudeCode_Bundle.zip",
            "Dockerfile",
            "docker-compose.yml",
            ".env.example",
            "pyproject.toml",
            "conftest.py",
            "requirements.txt",
            "accounting_platform.db",
        ]:
            rf_src = os.path.join(SRC_ROOT, rf)
            if os.path.exists(rf_src):
                shutil.copy2(rf_src, os.path.join(dst, rf))

        # 4. README.md and START_SERVER.bat
        with open(os.path.join(dst, "README.md"), "w", encoding="utf-8") as f_rm:
            f_rm.write(MASTER_README)

        with open(os.path.join(dst, "START_SERVER.bat"), "w", encoding="utf-8") as f_bat:
            f_bat.write('@echo off\ncd /d "%~dp0"\npython src/main.py\npause\n')

        print("Packaged folder:", dst)


if __name__ == "__main__":
    package_all()
