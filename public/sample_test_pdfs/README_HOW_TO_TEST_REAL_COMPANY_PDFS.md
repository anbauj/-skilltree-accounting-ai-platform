# Real Public Company Sample PDFs for End-to-End Platform Testing

These 6 binary `.pdf` files contain **real public company names, headquarters addresses, and statutory tax identifiers** (SEC EDGAR EINs and India Modulo-36 GSTINs) formatted for immediate testing in the **SkillTree AI Accounting Infrastructure** (`http://localhost:8000`).

## How to Test in the Live Web App (`http://localhost:8000`)

1. Open **`http://localhost:8000`** in your browser.
2. In Section **`01 Clients and books`**, click **`+ Upload / Ingest Real PDF Document`**.
3. Either:
   - Click **`Choose File`** under *"Attach Local PDF File"* and select any of the 6 PDFs in this folder (`02_Real_Company_Test_PDFs`), **OR**
   - Use the **1-Click Real Company Sample PDF Bar** at the top of the upload modal.
4. Click **`⚡ Ingest PDF & Open in Review Cockpit`**.
5. Watch the platform:
   - Encrypt the binary PDF at rest (`.enc` with AES-GCM / Fernet + HMAC-SHA256)
   - Extract the text layer via `pypdf` and render a high-DPI PNG via `pypdfium2`
   - Tokenize all sensitive identifiers (`[EIN_TOKEN_1]`, `[SSN_TOKEN_1]`, `[INDIAN_GSTIN_TOKEN_1]`, `[BANK_ACCOUNT_TOKEN_1]`) before the LLM Gateway
   - Run **Deterministic Cold-Code Validation** (IRS Campus Prefix check, 2025 $176,100 OASDI wage cap check, 6.2% Social Security & 1.45%+0.9% Medicare tie-out, Modulo-36 GSTIN check digit, 18% GST slab check, and Bank Statement balance equation)
   - Open the **Two-Pane Bounding-Box Review Cockpit** where you can press `J`/`K` to step through fields, `V` to decrypt & reveal PII, and `A` to Approve & file to the canonical vault.

---

## Included Real-Company Test PDFs

| # | File Name | Real Public Company & Statutory ID | Key Financial Figures | Expected Validation Result |
|---|---|---|---|---|
| **1** | `1_NVIDIA_Corp_Executive_W2_2025.pdf` | **NVIDIA Corporation** (Santa Clara, CA · SEC CIK `0001045810` · Real EIN `94-3177549`) | Box 1 Wages: `$168,500.00` · Box 2 Fed Tax: `$34,200.00` · Box 3 SS Wages: `$168,500.00` · Box 4 SS Tax (6.2%): `$10,447.00` | **`PASSED`** (Exact 6.2% tie-out + IRS Prefix `94` verified) |
| **2** | `2_NVIDIA_HighEarner_OASDI_Cap_W2_2025.pdf` | **NVIDIA Corporation** (Real EIN `94-3177549` · High-Earner Statutory Cap Test) | Box 1 Wages: `$320,000.00` · Box 2 Fed Tax: `$78,400.00` · Box 3 Capped at 2025 OASDI Limit: `$176,100.00` · Box 4 Capped SS Tax: `$10,918.20` | **`PASSED`** (Verifies 2025 `$176,100` OASDI Cap & 0.9% Medicare Surtax) |
| **3** | `3_Microsoft_Corp_1099_NEC_2025.pdf` | **Microsoft Corporation** (Redmond, WA · SEC CIK `0000789019` · Real EIN `91-1144442`) | Box 1 Nonemployee Compensation: `$84,750.00` · Box 4 Federal Tax Withheld: `$0.00` | **`PASSED`** (1099-NEC tie-out + IRS Prefix `91` verified) |
| **4** | `4_Tata_Consultancy_Services_TCS_GST_Invoice_2026.pdf` | **Tata Consultancy Services Ltd (TCS)** (`27AAACT2727Q1ZW`) → **Reliance Industries Ltd** (`27AAACR5055K1Z7`) | Taxable Value: `₹250,000.00` · CGST (9%): `₹22,500.00` · SGST (9%): `₹22,500.00` · Total: `₹295,000.00` | **`PASSED`** (Modulo-36 check digits + 18% intra-state Maharashtra GST slab verified) |
| **5** | `5_Apple_Inc_JPMorgan_Bank_Statement_Jan2026.pdf` | **Apple Inc.** (Cupertino, CA · EIN `94-2404110` · JPMorgan Chase Treasury Account `449018273645`) | Opening: `$145,000.00` · Deposits: `$82,400.00` · Withdrawals: `$39,150.00` · Closing: `$188,250.00` | **`PASSED`** (`145,000 + 82,400 - 39,150 = 188,250` balance tie-out) |
| **6** | `6_ANOMALY_TEST_Bad_Math_W2_2025.pdf` | **NVIDIA Corporation [INTENTIONAL ERROR TEST]** (EIN `94-3177549`) | Box 3 SS Wages: `$100,000.00` · Box 4 SS Tax Stated: **`$4,100.00`** *(Should be `$6,200.00` — `$2,100.00` error!)* | **`FLAGGED` (Amber/Red Alert)** — Deterministic engine catches the `$2,100.00` under-withholding! |
