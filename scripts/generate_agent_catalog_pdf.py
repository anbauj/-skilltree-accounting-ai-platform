"""
Generates the complete 12-Department, 48-Agent Catalog PDF
directly from src.orchestration.p1_agents.DEPARTMENT_CATALOG.
Style: Crisp white-background executive technical catalog.
"""

import os
import sys
import shutil

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)
from reportlab.pdfgen import canvas
from src.orchestration.p1_agents import DEPARTMENT_CATALOG

DOCS_PDF = os.path.join(ROOT_DIR, "docs", "SkillTree_48_Agents_Catalog.pdf")
PUBLIC_PDF = os.path.join(ROOT_DIR, "public", "SkillTree_48_Agents_Catalog.pdf")
ARTIFACT_PDF = "C:/Users/admin/.gemini/antigravity/brain/0476e146-6bad-41c6-94fd-8cc947823334/SkillTree_48_Agents_Catalog.pdf"

# High-contrast department colors tuned for crisp white paper
LIGHT_DEPT_COLORS = {
    "ONBOARDING": "#C2410C",
    "DOCUMENTS": "#7E22CE",
    "DEADLINES": "#B45309",
    "BOOKKEEPING": "#B91C1C",
    "TAX_RETURNS": "#BE185D",
    "BILLING": "#0E7490",
    "PRACTICE_OPS": "#047857",
    "KNOWLEDGE": "#1D4ED8",
    "CLIENT_COMMS": "#4338CA",
    "RISK_AND_QC": "#BE123C",
    "ADVISORY": "#0F766E",
    "AUDIT_SUPPORT": "#6D28D9",
}

# Practical business & CPA firm usefulness for every one of the 48 agents
USEFULNESS_MAP = {
    # 01. ONBOARDING
    "ONBOARD_ENGAGEMENT_LETTER": "Eliminates manual Word/PDF copy-pasting during tax season rush and prevents illegal AI processing by locking IRC §7216 / DPDP consent into onboarding.",
    "ONBOARD_KYC_COLLECTOR": "Protects the firm from AML/KYC penalties and client conflicts of interest before billable work begins.",
    "ONBOARD_SETUP_AGENT": "Saves 30–45 minutes of admin setup per new client and guarantees every engagement follows the exact same 5-folder vault taxonomy.",
    "ONBOARD_PRIOR_RETURN_IMPORTER": "Stops costly missed carryforwards (NOLs, capital losses, passive credits) when switching a new client from a prior CPA firm.",

    # 02. DOCUMENTS
    "DOC_MISSING_CHASER": "Cuts partner/staff 'chasing emails' by 80% and gets missing W-2s/1099s in weeks earlier without awkward manual follow-ups.",
    "DOC_INTAKE_EXTRACTOR": "Turns raw scanned PDFs into validated, bounding-box-anchored fields in seconds while keeping raw SSNs/EINs out of third-party LLM prompts.",
    "DOC_FILING_NAMING": "Ends the 'Final_v2_REAL.pdf' chaos by enforcing deterministic firm naming conventions and immutable vault filing.",
    "DOC_DUPLICATE_DETECTOR": "Prevents double-counting income or expenses when clients accidentally upload the same statement or amended form twice.",

    # 03. DEADLINES
    "DEADLINE_ENGINE": "Guarantees zero missed statutory dates by computing deadlines in deterministic code (handling DC Emancipation Day, weekends, and fiscal year-ends).",
    "DEADLINE_REMINDER_MONTH": "Gives managers a 30-day and 14-day early warning buffer so returns never pile up on April 14 or March 31.",
    "DEADLINE_NOTICE_READER": "Immediately flags high-urgency IRS CP2000 or India Sec 143(1) notices and computes response cutoffs before interest/penalties compound.",
    "DEADLINE_EXTENSION_STAGER": "Prepares Form 7004 / 4868 extension packets with safe-harbor tax estimates automatically when source docs are still missing at T-14 days.",

    # 04. BOOKKEEPING
    "BOOKKEEPING_CATEGORIZER": "Automates 85–90% of routine bank feed coding using firm rules first and historical client patterns second, routing only uncertain items to humans.",
    "BOOKKEEPING_RECONCILER": "Solves bank clearing delays (±5-day proximity matching) and isolates exact fee discrepancies (e.g., $35 wire fees) as staged journal entries.",
    "BOOKKEEPING_ANOMALY_SCANNER": "Catches commingled personal expenses, duplicate vendor bills, and unusual weekend wires before they distort P&L or trigger audit flags.",
    "BOOKKEEPING_MONTH_CLOSE": "Turns a multi-day month-end scramble into a repeatable checklist by tying out AR, AP, payroll, and GST input credits automatically.",

    # 05. TAX RETURNS
    "TAX_RETURN_DRAFTER": "Accelerates tax prep by pre-populating return schedules with clickable page/bounding-box tie-outs while keeping the CPA strictly in control of signing.",
    "TAX_PRIOR_YEAR_MATCHER": "Instantly spots missing 1099s or 50%+ swings vs. last year's return—catching omissions before the client ever signs.",
    "TAX_REVIEW_ASSISTANT": "Runs deterministic math diagnostics (OASDI $176.1k cap, 0.9% Additional Medicare surtax, GST slabs) so Senior Reviewers focus on judgment, not calculator checks.",
    "TAX_BASIS_TRACKER": "Prevents disallowed loss deductions and IRS basis audits by maintaining an exact Form 7203 shareholder stock/debt basis rollforward.",

    # 06. BILLING
    "BILLING_INVOICE_DRAFTER": "Stops revenue leakage by converting tracked WIP and engagement milestones into clear client-ready invoices on time.",
    "BILLING_COLLECTIONS": "Improves firm cashflow and reduces DSO with polite, scheduled AR aging reminders—without requiring partners to chase overdue bills.",
    "BILLING_PAYMENT_MATCHER": "Eliminates manual Stripe/ACH/UPI payout reconciliation by matching net settlements and gateway fees directly to open AR.",
    "BILLING_SCOPE_CREEP_WATCHER": "Protects realization rates by alerting partners the moment a fixed-fee client exceeds 85% of budgeted hours.",

    # 07. PRACTICE OPS
    "OPS_DAILY_DIGEST": "Gives partners a 60-second 'Morning Page' every day: what is due in 14 days, what is stuck in review, and who is overloaded.",
    "OPS_CAPACITY_PLANNER": "Prevents tax-season burnout by forecasting staff hours against upcoming statutory deadlines weeks in advance.",
    "OPS_TIMESHEET_KEEPER": "Recovers lost billable minutes by reconstructing draft daily timesheets from actual completed reviews and workpapers.",
    "OPS_BOTTLENECK_ESCALATOR": "Stops returns from silently sitting in a reviewer's inbox for days by triggering SLA escalations at 48 hours.",

    # 08. KNOWLEDGE
    "KNOWLEDGE_RESEARCH_ASSISTANT": "Prevents LLM hallucinated tax law by enforcing strict authority ranking (Statute > Regulation > Guidance > SOP) and returning NOT_FOUND when unsupported.",
    "KNOWLEDGE_MEMO_DRAFTER": "Cuts tax research memo drafting time in half while preserving strict Facts / Issue / Authorities / Analysis structure for partner sign-off.",
    "KNOWLEDGE_SOP_COACH": "Accelerates junior staff onboarding by answering 'how does our firm format this workpaper?' without interrupting senior managers.",
    "KNOWLEDGE_LAW_CHANGE_WATCHER": "Keeps the firm's compliance calendars and statutory caps current when IRS, CBDT, or GSTN issue new circulars or extensions.",

    # 09. CLIENT COMMS
    "COMMS_INBOX_TRIAGE": "Stops urgent tax notices or document attachments from getting buried in shared firm inboxes, while quarantining prompt-injection emails.",
    "COMMS_STATUS_UPDATER": "Answers 'Where is my tax return?' instantly using live workflow status—freeing staff from repetitive status-check emails.",
    "COMMS_QUERY_CONSOLIDATOR": "Delivers a cleaner client experience by bundling 10 scattered bookkeeping questions into one neat weekly digest.",
    "COMMS_MEETING_BRIEF": "Makes every partner look hyper-prepared before client calls with a 1-page summary of open items, AR balance, and upcoming due dates.",

    # 10. RISK & QC
    "AI_USE_POLICY_MONITOR": "Acts as the firm's always-on compliance officer: blocks unconsented AI calls, stops prompt injections, and enforces budget ceilings.",
    "RISK_CONSENT_AUDITOR": "Guarantees zero IRC §7216 or DPDP Act 2023 violations by automatically halting AI extraction if a client's consent expires or is revoked.",
    "RISK_HASH_CHAIN_VERIFIER": "Provides mathematical, tamper-evident proof (SHA-256 chain) of every AI action and human approval for regulators and peer reviews.",
    "RISK_WISP_EVIDENCE_EXPORTER": "Makes FTC Safeguards Rule / SOC-2 / WISP compliance audits effortless by exporting encryption, RBAC, and PII reveal logs on demand.",

    # 11. ADVISORY
    "ADVISORY_VARIANCE_ANALYST": "Elevates compliance clients into higher-margin monthly advisory retainers with crisp budget-vs-actual board commentary.",
    "ADVISORY_CASHFLOW_FORECASTER": "Helps business-owner clients avoid cash crunches with a deterministic 13-week runway model tied to real AR/AP and tax dates.",
    "ADVISORY_SCORP_COMP_CHECKER": "Protects S-Corp clients from IRS reasonable-compensation recharacterization audits by monitoring W-2 officer salary vs. distribution ratios.",
    "ADVISORY_TAX_PROJECTION": "Eliminates April tax-bill surprises by calculating accurate 100%/110% safe-harbor quarterly estimated tax vouchers.",

    # 12. AUDIT SUPPORT
    "AUDIT_PBC_TIEOUT": "Cuts audit fieldwork friction by tracking Prepared-By-Client lists and linking every sample item straight to its underlying voucher.",
    "AUDIT_SAMPLING_GENERATOR": "Generates AICPA AU-C 530 compliant, seed-reproducible Monetary Unit Samples in seconds without spreadsheet errors.",
    "AUDIT_CUTOFF_TESTER": "Detects premature revenue recognition or unrecorded liabilities across the ±5-day fiscal year-end cutoff window.",
    "AUDIT_44AB_CLAUSE_CHECKER": "Prevents Form 3CD (Sec 44AB) and GAAP disclosure mismatches by cross-checking every clause against underlying TDS and GST ledgers.",
}


class CatalogCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pages = []

    def showPage(self):
        self.pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self.pages)
        for page in self.pages:
            self.__dict__.update(page)
            self.draw_page_number(num_pages)
            super().showPage()
        super().save()

    def draw_page_number(self, total_pages):
        w, h = letter
        self.saveState()
        self.setFont("Courier-Bold", 8)
        self.setFillColor(colors.HexColor("#0284C7"))
        self.drawRightString(w - 28, 22, f"PAGE {self._pageNumber:02d} OF {total_pages:02d}")
        self.restoreState()


def draw_bg(canv, doc):
    canv.saveState()
    w, h = letter
    canv.setFillColor(colors.HexColor("#FFFFFF"))
    canv.rect(0, 0, w, h, fill=True, stroke=False)

    canv.setStrokeColor(colors.HexColor("#CBD5E1"))
    canv.setLineWidth(1)
    canv.rect(18, 18, w - 36, h - 36, fill=False, stroke=True)

    # Corner registration ticks
    canv.setStrokeColor(colors.HexColor("#0284C7"))
    canv.setLineWidth(1.5)
    canv.line(18, h - 18, 30, h - 18); canv.line(18, h - 18, 18, h - 30)
    canv.line(w - 18, h - 18, w - 30, h - 18); canv.line(w - 18, h - 18, w - 18, h - 30)
    canv.line(18, 18, 30, 18); canv.line(18, 18, 18, 30)
    canv.line(w - 18, 18, w - 30, 18); canv.line(w - 18, 18, w - 18, 30)

    # Header
    canv.setFillColor(colors.HexColor("#0284C7"))
    canv.setFont("Courier-Bold", 8)
    canv.drawString(28, h - 31, "SKILLTREE // COMPLETE 12-DEPARTMENT & 48-AGENT CATALOG")
    canv.setFillColor(colors.HexColor("#475569"))
    canv.setFont("Courier", 7.5)
    canv.drawRightString(w - 28, h - 31, "ROLES · AUTONOMY GATES · PRACTICAL FIRM VALUE")
    canv.setStrokeColor(colors.HexColor("#E2E8F0"))
    canv.setLineWidth(0.75)
    canv.line(28, h - 36, w - 28, h - 36)

    # Footer
    canv.line(28, 32, w - 28, 32)
    canv.setFont("Courier", 7.5)
    canv.setFillColor(colors.HexColor("#64748B"))
    canv.drawString(28, 22, "AGENTS PREPARE, PEOPLE DECIDE • DETERMINISTIC CODE FIRST • ZERO-TRUST PII AIRLOCK")
    canv.restoreState()


def build_catalog_pdf():
    os.makedirs(os.path.dirname(DOCS_PDF), exist_ok=True)
    doc = SimpleDocTemplate(
        DOCS_PDF,
        pagesize=letter,
        leftMargin=26,
        rightMargin=26,
        topMargin=44,
        bottomMargin=42,
    )

    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("Title", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=18, leading=21, textColor=colors.HexColor("#0F172A"), spaceAfter=4)
    sub_st = ParagraphStyle("Sub", parent=styles["Normal"], fontName="Courier-Bold", fontSize=8.5, leading=11, textColor=colors.HexColor("#0284C7"), spaceAfter=10)
    sec_st = ParagraphStyle("Sec", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=colors.HexColor("#0F172A"), spaceAfter=4)
    body_st = ParagraphStyle("Body", parent=styles["Normal"], fontName="Helvetica", fontSize=7.8, leading=10.5, textColor=colors.HexColor("#1E293B"))
    mono_st = ParagraphStyle("Mono", parent=styles["Normal"], fontName="Courier", fontSize=7.0, leading=9.5, textColor=colors.HexColor("#475569"))
    card_head_st = ParagraphStyle("CH", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=colors.HexColor("#0F172A"))

    story = []

    # =========================================================================
    # PAGE 1: EXECUTIVE OVERVIEW & 12-DEPARTMENT MATRIX
    # =========================================================================
    story.append(Paragraph("Every AI Agent An Accounting Firm Needs", title_st))
    story.append(Paragraph("COMPLETE REFERENCE GUIDE: 12 DEPARTMENTS · 48 SPECIALIZED AGENTS · ROLES & BUSINESS IMPACT", sub_st))

    story.append(Paragraph(
        "This catalog documents all <b>48 connected agents</b> across the firm's <b>12 operational departments</b>. "
        "Every agent follows three ironclad architectural rules: (1) <b>Agents prepare, people decide</b>—no agent ever signs, files, or posts to a ledger autonomously; "
        "(2) <b>Deterministic first, AI second</b>—all tax math, statutory caps, and calendar deadlines run in tested Python code; and "
        "(3) <b>Least data, least privilege</b>—sensitive PII is tokenized via AES-GCM-256 before any model call.",
        body_st
    ))
    story.append(Spacer(1, 6))

    # Autonomy Legend Table
    aut_rows = [
        [
            Paragraph("<b>AUTONOMY GATE</b>", card_head_st),
            Paragraph("<b>MEANING</b>", card_head_st),
            Paragraph("<b>HUMAN CONTROL & FIRM EXAMPLES</b>", card_head_st),
        ],
        [
            Paragraph("<font color='#475569'><b>L0 · Suggest</b></font>", body_st),
            Paragraph("Read-only research & recommendations", body_st),
            Paragraph("Statutory research citations, SOP coaching, capacity planning. Zero state changes.", body_st),
        ],
        [
            Paragraph("<font color='#0369A1'><b>L1 · Prepare</b></font>", body_st),
            Paragraph("Drafts workpapers & staged entries in sandbox", body_st),
            Paragraph("W-2/1099/GST extraction, return drafting, basis schedules, audit sampling. CPA reviews before applying.", body_st),
        ],
        [
            Paragraph("<font color='#047857'><b>L2 · Internal Reversible</b></font>", body_st),
            Paragraph("Modifies internal state with undo & audit log", body_st),
            Paragraph("Canonical vault filing, duplicate hash blocking, inbox triage routing, client folder setup.", body_st),
        ],
        [
            Paragraph("<font color='#B45309'><b>L3 · External Approved</b></font>", body_st),
            Paragraph("Stages client emails, letters & invoices", body_st),
            Paragraph("Missing-document chasers, engagement letters, AR collection reminders. Sent ONLY after named human click.", body_st),
        ],
        [
            Paragraph("<font color='#BE123C'><b>L4 · Auto Low-Risk</b></font>", body_st),
            Paragraph("Runs on schedule within hard internal limits", body_st),
            Paragraph("Daily 'Morning Page' partner digest, 30-day deadline alerts, SHA-256 audit chain integrity sweeps.", body_st),
        ],
    ]
    aut_tbl = Table(aut_rows, colWidths=[105, 165, 290])
    aut_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#FFFFFF")),
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(aut_tbl)
    story.append(Spacer(1, 8))

    # 12-Department Quick Index Grid
    story.append(Paragraph("12-Department Constellation Index", sec_st))
    idx_rows = [[
        Paragraph("<b>NODE</b>", card_head_st),
        Paragraph("<b>DEPARTMENT</b>", card_head_st),
        Paragraph("<b>4 CONNECTED AGENTS</b>", card_head_st),
        Paragraph("<b>CORE OUTCOME FOR THE FIRM</b>", card_head_st),
    ]]
    dept_outcomes = {
        "ONBOARDING": "Zero-friction intake, §7216/DPDP consent & carryforwards",
        "DOCUMENTS": "Faster client collection, real PDF OCR & canonical vault filing",
        "DEADLINES": "100% on-time filings with holiday & fiscal year-end rolls",
        "BOOKKEEPING": "Clean books via 3-layer coding & ±5d proximity matching",
        "TAX_RETURNS": "Zero math errors with OASDI/GST tie-outs & basis tracking",
        "BILLING": "Zero unbilled WIP leakage & faster AR collections",
        "PRACTICE_OPS": "Partner visibility via Morning Page & SLA bottleneck alerts",
        "KNOWLEDGE": "Citation-backed tax research (zero hallucinated law)",
        "CLIENT_COMMS": "Inbox triage, prompt-injection quarantine & batched queries",
        "RISK_AND_QC": "Immutable SHA-256 audit proof & FTC Safeguards / WISP",
        "ADVISORY": "Higher-margin vCFO KPIs, 13-wk cashflow & S-Corp comp",
        "AUDIT_SUPPORT": "Reproducible MUS sampling, PBC tie-outs & Form 3CD checks",
    }
    for d in DEPARTMENT_CATALOG:
        col_hex = LIGHT_DEPT_COLORS.get(d["id"], "#0F172A")
        ag_names = ", ".join(a["name"] for a in d["agents"])
        idx_rows.append([
            Paragraph(f"<font color='{col_hex}'><b>{d['node_number']}</b></font>", body_st),
            Paragraph(f"<font color='{col_hex}'><b>{d['title']}</b></font>", body_st),
            Paragraph(ag_names, mono_st),
            Paragraph(dept_outcomes.get(d["id"], ""), body_st),
        ])

    idx_tbl = Table(idx_rows, colWidths=[38, 95, 222, 205])
    idx_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 2.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(idx_tbl)
    story.append(PageBreak())

    # =========================================================================
    # PAGES 2–7: 2 DEPARTMENTS PER PAGE (8 DETAILED AGENT CARDS PER PAGE)
    # =========================================================================
    for page_idx in range(0, len(DEPARTMENT_CATALOG), 2):
        pair = DEPARTMENT_CATALOG[page_idx:page_idx + 2]
        for dept_pos, dept in enumerate(pair):
            dcol = LIGHT_DEPT_COLORS.get(dept["id"], "#0F172A")
            story.append(Paragraph(
                f"<font color='{dcol}'><b>NODE {dept['node_number']} // {dept['title']}</b></font> "
                f"<font color='#475569' size='8'>({len(dept['agents'])} Connected Agents · {dept_outcomes.get(dept['id'], '')})</font>",
                sec_st
            ))

            agent_rows = []
            for ag in dept["agents"]:
                aid = ag["agent_id"]
                useful = USEFULNESS_MAP.get(aid, ag["purpose"])
                left_col = [
                    Paragraph(f"<font color='{dcol}'><b>{ag['name']}</b></font> <font color='#64748B'>({ag['priority']})</font>", card_head_st),
                    Paragraph(f"<font color='#0369A1'><b>{aid}</b></font>", mono_st),
                    Paragraph(f"Spec: {ag['file_slug']}", mono_st),
                    Paragraph(f"Gate: <b>L{ag['autonomy_level']}</b> (Max L{ag['max_autonomy']}) · {ag['connected_system']}", mono_st),
                ]
                right_col = [
                    Paragraph(f"<b>Role:</b> {ag['purpose']}", body_st),
                    Spacer(1, 2),
                    Paragraph(f"<font color='#047857'><b>How it is useful:</b></font> {useful}", body_st),
                    Spacer(1, 2),
                    Paragraph(f"<font color='#475569'><b>Trigger:</b> {ag['triggers']} · <b>Human Gate:</b> {ag['human_gate']}</font>", mono_st),
                ]
                agent_rows.append([left_col, right_col])

            dept_tbl = Table(agent_rows, colWidths=[175, 385])
            dept_tbl.setStyle(TableStyle([
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F8FAFC")]),
                ("BOX", (0, 0), (-1, -1), 1.2, colors.HexColor(dcol)),
                ("LINEBELOW", (0, 0), (-1, -2), 0.6, colors.HexColor("#CBD5E1")),
                ("LINEBEFORE", (1, 0), (1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            story.append(dept_tbl)
            if dept_pos == 0:
                story.append(Spacer(1, 12))

        if page_idx + 2 < len(DEPARTMENT_CATALOG):
            story.append(PageBreak())

    doc.build(story, canvasmaker=CatalogCanvas, onFirstPage=draw_bg, onLaterPages=draw_bg)
    shutil.copyfile(DOCS_PDF, PUBLIC_PDF)
    shutil.copyfile(DOCS_PDF, ARTIFACT_PDF)
    print("Built white-background 48-Agent Catalog PDF at:", DOCS_PDF)


if __name__ == "__main__":
    build_catalog_pdf()
