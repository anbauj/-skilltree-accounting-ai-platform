import os
import shutil
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.pdfgen import canvas

PDF_OUTPUT_PATH = r"C:\Users\admin\.gemini\antigravity\scratch\accounting-ai-platform\docs\Accounting_AI_Platform_Master_Notes.pdf"
PUBLIC_COPY_PATH = r"C:\Users\admin\.gemini\antigravity\scratch\accounting-ai-platform\public\Accounting_AI_Platform_Master_Notes.pdf"

# ---------------------------------------------------------
# Dynamic Two-Pass Canvas for Running Header & Footer
# ---------------------------------------------------------
class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, total_pages):
        self.saveState()
        page_w, page_h = letter
        
        # Suppress running header on cover page (page 1)
        if self._pageNumber > 1:
            # Header rule & text
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.75)
            self.line(44, page_h - 40, page_w - 44, page_h - 40)
            
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(colors.HexColor("#1E293B"))
            self.drawString(44, page_h - 34, "SKILLTREE · AI INFRASTRUCTURE FOR ACCOUNTING FIRMS")
            
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#64748B"))
            self.drawRightString(page_w - 44, page_h - 34, "ARCHITECTURE, EVOLUTION & MASTER NOTES")

        # Running Footer (all pages)
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(44, 45, page_w - 44, 45)

        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(44, 32, "Confidential · Internal Architectural Blueprint & Comprehensive Reference Notes")
        
        page_str = f"Page {self._pageNumber} of {total_pages}"
        self.drawRightString(page_w - 44, 32, page_str)
        self.restoreState()


# ---------------------------------------------------------
# Helpers to build visual callout cards & headers
# ---------------------------------------------------------
def make_callout(title, body_text, style_title, style_body, color_hex="#2563EB", bg_hex="#F8FAFC", width=524):
    content = [
        Paragraph(f"<b><font color='{color_hex}'>{title}</font></b>", style_title),
        Spacer(1, 4),
        Paragraph(body_text, style_body)
    ]
    t = Table([[content]], colWidths=[width])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(bg_hex)),
        ('LINELEFT', (0, 0), (-1, -1), 3.5, colors.HexColor(color_hex)),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
    ]))
    return t

def make_section_header(num_str, title_str, style_h1, width=524, bar_color="#1E3A8A"):
    text = f"<font color='{bar_color}'><b>SECTION {num_str}</b></font>  |  <b>{title_str}</b>"
    p = Paragraph(text, style_h1)
    hr = HRFlowable(width="100%", thickness=1.5, color=colors.HexColor(bar_color), spaceBefore=4, spaceAfter=10)
    return [p, hr]


def build_pdf():
    os.makedirs(os.path.dirname(PDF_OUTPUT_PATH), exist_ok=True)
    doc = SimpleDocTemplate(
        PDF_OUTPUT_PATH,
        pagesize=letter,
        leftMargin=44,
        rightMargin=44,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()

    # Base typography definitions
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#2563EB"),
        spaceAfter=14
    )

    meta_style = ParagraphStyle(
        'DocMeta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#64748B")
    )

    h1_style = ParagraphStyle(
        'SectionH1',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=14,
        spaceAfter=2
    )

    h2_style = ParagraphStyle(
        'SectionH2',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=10,
        spaceAfter=4
    )

    h3_style = ParagraphStyle(
        'SectionH3',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#0D9488"),
        spaceBefore=6,
        spaceAfter=2
    )

    body_style = ParagraphStyle(
        'BodyDark',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.8,
        leading=12.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=6
    )

    bullet_style = ParagraphStyle(
        'BulletText',
        parent=body_style,
        leftIndent=14,
        firstLineIndent=-10,
        spaceAfter=4
    )

    callout_title = ParagraphStyle(
        'CalloutTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#0F172A")
    )

    callout_body = ParagraphStyle(
        'CalloutBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155")
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=colors.white
    )

    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.8,
        leading=10.5,
        textColor=colors.HexColor("#1E293B")
    )

    table_cell_bold = ParagraphStyle(
        'TableCellBold',
        parent=table_cell_style,
        fontName='Helvetica-Bold'
    )

    code_style = ParagraphStyle(
        'CodeSnippet',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#0F172A")
    )

    story = []

    # =========================================================
    # COVER / HEADER BANNER
    # =========================================================
    story.append(Paragraph("SKILLTREE · ACCOUNTING AI PLATFORM", title_style))
    story.append(Paragraph("Architectural Blueprint, Evolution Notes, Security Protocols & Future Roadmap", subtitle_style))
    
    meta_text = (
        "<b>Document Status:</b> Production Master Notes & System Architecture · <b>Version:</b> 1.2 · "
        "<b>Date:</b> November 2026<br/>"
        "<b>Jurisdictions Covered:</b> US Pack (IRC §7216, Circular 230, WISP) & India Pack (DPDP 2023, ICAI Standards, GSTN)<br/>"
        "<b>Core Axiom:</b> <i>Agents Prepare, People Decide · Deterministic Code for Math & Dates · LLMs for Language</i>"
    )
    story.append(Paragraph(meta_text, meta_style))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=14))

    # =========================================================
    # SECTION 1: THE BASIC IDEA & CORE PROBLEM DEFINITION
    # =========================================================
    story.extend(make_section_header("01", "THE BASIC IDEA & THE ACCOUNTING BOTTLENECK", h1_style))
    
    p1 = (
        "Modern accounting and CPA firms (10 to 200 staff) spend <b>35% to 45% of billable staff time</b> on manual, repetitive "
        "administrative ingestion: chasing missing receipts, re-keying Form W-2s and 1099s into tax software, cross-referencing bank statements "
        "against general ledgers, tracking filing dates across statutory extensions, and reading government audit notices. "
        "However, accounting is governed by strict statutory liability (AICPA, IRS Circular 230, IRC §7216, ICAI Code of Ethics)."
    )
    story.append(Paragraph(p1, body_style))

    story.append(make_callout(
        "Why Generic AI / Chatbots Fail in Accounting (The Hallucination Danger)",
        "Traditional generative AI is probabilistic and prone to hallucination. A model that hallucinates an extra depreciation expense "
        "or invents an April 17 deadline when the statutory date is April 15 creates catastrophic malpractice liability. "
        "<b>Solution:</b> The platform splits operations into two non-negotiable halves: <b>Deterministic Code</b> for all math, dates, and ledger sync; "
        "and <b>Zero-Retention LLMs</b> strictly for layout reading, classification, language drafting, and synthesis.",
        callout_title, callout_body, color_hex="#DC2626", bg_hex="#FEF2F2"
    ))
    story.append(Spacer(1, 10))

    # =========================================================
    # SECTION 2: THE 7 CORE PHILOSOPHICAL DESIGN PRINCIPLES
    # =========================================================
    story.extend(make_section_header("02", "THE 7 FOUNDATIONAL DESIGN PRINCIPLES", h1_style))
    
    principles = [
        ("1. Agents Prepare, People Decide", "No AI agent ever signs a tax return, releases client funds, files an ITR, or gives definitive accounting advice autonomously. Humans retain 100% legal ownership of professional judgments."),
        ("2. Deterministic First, AI Second", "Statutory tax calculations, deadline calendar arithmetic, tie-out balancing, and ledger reconciliation logic run in tested Python code, never in probabilistic LLM token generators."),
        ("3. One Platform, Many Agents", "All department agents share the same authorization gateway, policy engine, append-only audit log, PII vault, and evaluation harness. No rogue or ad-hoc scripts."),
        ("4. Least Data, Least Privilege", "Agents only see the exact engagement and document fields required. PII (SSN, EIN, PAN, Bank Accounts) is tokenized before model dispatch and encrypted at rest."),
        ("5. Everything is Cryptographically Traceable", "Every prompt, response, confidence score, bounding-box coordinate, human approval, and override is permanently recorded in an immutable, hash-chained SHA-256 audit log."),
        ("6. Earned Autonomy (Graduation Model)", "Agents start at L0 (Suggest) or L1 (Prepare sandbox). Promotion to higher autonomy requires measured accuracy on golden datasets, zero critical errors, and explicit Partner approval."),
        ("7. Integrate, Don't Replace", "QuickBooks Online, Xero, TallyPrime, and TaxDome remain the systems of record. The AI infrastructure acts as an intelligent orchestration layer on top.")
    ]
    for title_txt, desc_txt in principles:
        story.append(Paragraph(f"• <b><font color='#1E3A8A'>{title_txt}:</font></b> {desc_txt}", bullet_style))
    story.append(Spacer(1, 10))

    # Autonomy Levels Table
    story.append(Paragraph("<b>Table 2.1: Autonomy Levels & Regulatory Guardrails</b>", h2_style))
    autonomy_data = [
        [Paragraph("<b>Level</b>", table_header_style), Paragraph("<b>Designation</b>", table_header_style), Paragraph("<b>Operational Scope</b>", table_header_style), Paragraph("<b>Human Gate</b>", table_header_style), Paragraph("<b>Permitted Examples</b>", table_header_style)],
        [Paragraph("<b>L0</b>", table_cell_bold), Paragraph("Suggest Only", table_cell_style), Paragraph("Displays advice or suggestions in UI; human performs work", table_cell_style), Paragraph("None (Passive)", table_cell_style), Paragraph("Tax research memos, capacity reallocations", table_cell_style)],
        [Paragraph("<b>L1</b>", table_cell_bold), Paragraph("Prepare Sandbox", table_cell_style), Paragraph("Creates draft artifact in staging; human must review and apply", table_cell_style), Paragraph("Mandatory Reviewer Gate", table_cell_style), Paragraph("Workpapers, W-2 extractions, staged journal entries", table_cell_style)],
        [Paragraph("<b>L2</b>", table_cell_bold), Paragraph("Internal Reversible", table_cell_style), Paragraph("Changes internal system state with full undo and audit trail", table_cell_style), Paragraph("Undo Available", table_cell_style), Paragraph("Document renaming, folder filing, task creation", table_cell_style)],
        [Paragraph("<b>L3</b>", table_cell_bold), Paragraph("External Approved", table_cell_style), Paragraph("Sends communications or syncs to ledger only after approval", table_cell_style), Paragraph("Named Human Sign-Off", table_cell_style), Paragraph("Client emails, fee engagement letters, ledger posting", table_cell_style)],
        [Paragraph("<b>L4</b>", table_cell_bold), Paragraph("Autonomous Low-Risk", table_cell_style), Paragraph("Executes independently on schedules within hard bounded limits", table_cell_style), Paragraph("Exception Alert Only", table_cell_style), Paragraph("Internal deadline digests, morning status summaries", table_cell_style)]
    ]
    t_autonomy = Table(autonomy_data, colWidths=[36, 85, 150, 110, 143])
    t_autonomy.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t_autonomy)
    story.append(Spacer(1, 14))

    # =========================================================
    # SECTION 3: REGULATORY COMPLIANCE & PII VAULT ARCHITECTURE
    # =========================================================
    story.extend(make_section_header("03", "REGULATORY COMPLIANCE & DATA SECURITY ARCHITECTURE", h1_style))
    
    story.append(Paragraph(
        "Accounting firms handle the most sensitive data in society: Social Security Numbers, Bank Feeds, Payroll, and Corporate Tax Filings. "
        "A compliant AI architecture must embed regulatory boundaries into the code itself.", body_style
    ))

    # US vs India Pack Table
    story.append(Paragraph("<b>Table 3.1: Jurisdiction Packs Breakdown</b>", h2_style))
    jurisdiction_data = [
        [Paragraph("<b>Pillars</b>", table_header_style), Paragraph("<b>US Jurisdiction Pack</b>", table_header_style), Paragraph("<b>India Jurisdiction Pack</b>", table_header_style)],
        [Paragraph("<b>Statutory Consent</b>", table_cell_bold), Paragraph("<b>IRC §7216 & Treas. Reg. §301.7216-3:</b> Criminal penalties for unauthorized disclosure of tax return info. Prior signed written consent required before dispatch to cloud AI.", table_cell_style), Paragraph("<b>DPDP Act 2023:</b> Digital Personal Data Protection Act requires purpose-limited, verifiable consent and Data Fiduciary controls.", table_cell_style)],
        [Paragraph("<b>Professional Supervision</b>", table_cell_bold), Paragraph("<b>Treasury Circular 230:</b> Direct supervisory duty of partners over all workpapers and automated preparation software.", table_cell_style), Paragraph("<b>ICAI Code of Ethics:</b> Chartered Accountants bound by Clause 1 Part I Second Schedule confidentiality mandates.", table_cell_style)],
        [Paragraph("<b>Security Mandate</b>", table_cell_bold), Paragraph("<b>FTC Safeguards Rule & WISP:</b> Written Information Security Plan, vendor auditing, multi-factor authentication, encryption at rest.", table_cell_style), Paragraph("<b>RBI & GSTN Security Guidelines:</b> Encrypted payload transfers, audited API keys, local data residency.", table_cell_style)],
        [Paragraph("<b>Supported Tax Forms</b>", table_cell_bold), Paragraph("Form 1040, 1120-S, 1065, 1120, W-2, 1099-NEC, 941, FBAR", table_cell_style), Paragraph("ITR-1 through ITR-6, GSTR-1, GSTR-3B, Tax Audit 44AB, TDS 24Q/26Q, MCA ROC", table_cell_style)]
    ]
    t_jur = Table(jurisdiction_data, colWidths=[90, 217, 217])
    t_jur.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0D9488")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F0FDFA")]),
    ]))
    story.append(t_jur)
    story.append(Spacer(1, 10))

    story.append(make_callout(
        "Cryptographic PII Vault Architecture (Zero Plaintext at Rest)",
        "<b>Layout-Aware Tokenization:</b> Before document text reaches any LLM, <code>LayoutAwarePIIRedactor</code> scans for SSNs, EINs, PANs, and Bank Accounts. "
        "It substitutes tokens (e.g. <code>[SSN_TOKEN_1]</code>) while recording bounding box offsets.<br/>"
        "<b>Authenticated Encryption:</b> Raw PII is encrypted at rest using an Authenticated Stream Cipher (HMAC-SHA256 Encrypt-then-MAC, <code>enc:v1:...</code>).<br/>"
        "<b>Masked Presentation & Audited Reveal:</b> Staff see <code>***-**-6789</code> by default. An authorized user clicking 'Reveal PII' triggers "
        "a decryption query that writes an immutable <code>PII_FIELD_REVEALED</code> audit log entry.",
        callout_title, callout_body, color_hex="#059669", bg_hex="#F0FDF4"
    ))
    story.append(Spacer(1, 14))

    # =========================================================
    # SECTION 4: SYSTEM & DATA ARCHITECTURE
    # =========================================================
    story.extend(make_section_header("04", "SYSTEM & DATA ARCHITECTURE (LAYERED ENTERPRISE BLUEPRINT)", h1_style))
    
    story.append(Paragraph(
        "The platform architecture follows an 8-layer model ensuring strict separation of concerns, isolation of client records, "
        "and sandboxed tool execution.", body_style
    ))

    arch_layers = [
        ("Layer 1: Ingestion Channels", "Client portal uploads, secure email inboxes, staff desktop workspaces, and Slack/Teams alerts."),
        ("Layer 2: API Gateway & Auth", "Enforces tenant isolation, verified HMAC-SHA256 Bearer tokens, RBAC roles (Partner, Manager, Senior, Staff, Bookkeeper), and rate limiting."),
        ("Layer 3: Orchestration & Policy Engine", "Resumable workflow state-machine. Checks kill switches, budget spend, L0-L4 ceilings, and IRC §7216 consent before any activity executes."),
        ("Layer 4: 12-Department Agent Catalog", "Autonomous workers scoped to discrete operational boundaries (Documents, Deadlines, Bookkeeping, Tax, Billing, Ops, Knowledge, Comms, Risk, Advisory, Audit)."),
        ("Layer 5: Shared Platform Services", "OCR layout parsing, PII Tokenizer Vault, Document AI schema validators, Zero-Retention LLM Gateway, and Statutory Rule Calculators."),
        ("Layer 6: Scoped Integration Gateway", "Read-broad, write-staged connectors to QuickBooks Online, Xero, TallyPrime, and TaxDome. Direct mutations to ledgers without staged approval are physically blocked."),
        ("Layer 7: Cryptographic Data Layer", "Multi-tenant operational relational store, Encrypted object storage (S3/Blob), and Append-only Hash-Chained Audit Logs."),
        ("Layer 8: Governance & Evaluation", "Continuous shadow-mode benchmarking, golden dataset evaluation, spend/token tracking, and automated drift alerts.")
    ]
    for l_title, l_desc in arch_layers:
        story.append(Paragraph(f"• <b><font color='#0D9488'>{l_title}:</font></b> {l_desc}", bullet_style))
    story.append(Spacer(1, 10))

    # Core Entity Model
    story.append(Paragraph("<b>Table 4.1: Core Data Entities & Schema Relationships</b>", h2_style))
    entity_data = [
        [Paragraph("<b>Entity</b>", table_header_style), Paragraph("<b>Key Fields & Primary Identifiers</b>", table_header_style), Paragraph("<b>Compliance & Operational Purpose</b>", table_header_style)],
        [Paragraph("<code>tenants</code>", table_cell_bold), Paragraph("<code>id (UUID), name, jurisdiction ('US'|'IN')</code>", table_cell_style), Paragraph("Multi-tenant boundary ensuring clean data partitioning.", table_cell_style)],
        [Paragraph("<code>clients</code>", table_cell_bold), Paragraph("<code>id, tenant_id, name, entity_type, tax_id_tokenized</code>", table_cell_style), Paragraph("Master entity profile (Individual, S-Corp, Partnership, Pvt Ltd).", table_cell_style)],
        [Paragraph("<code>consents</code>", table_cell_bold), Paragraph("<code>id, client_id, purpose, vendor, valid_from, valid_until</code>", table_cell_style), Paragraph("Tracks signed IRC §7216 / DPDP consent records. Evaluated pre-inference.", table_cell_style)],
        [Paragraph("<code>documents</code>", table_cell_bold), Paragraph("<code>id, client_id, file_name, storage_path, content_hash, doc_type</code>", table_cell_style), Paragraph("Raw document tracking, SHA-256 duplicate detection, canonical filing path.", table_cell_style)],
        [Paragraph("<code>document_extractions</code>", table_cell_bold), Paragraph("<code>id, document_id, field_name, encrypted_raw_value, bbox, conf</code>", table_cell_style), Paragraph("Anchored field values with page coordinates <code>[ymin, xmin, ymax, xmax]</code>.", table_cell_style)],
        [Paragraph("<code>workflow_executions</code>", table_cell_bold), Paragraph("<code>id, workflow_name, status, current_step, state_data</code>", table_cell_style), Paragraph("Resumable state machine checkpoints; holds encrypted token vault JSON.", table_cell_style)],
        [Paragraph("<code>review_queue_items</code>", table_cell_bold), Paragraph("<code>id, document_id, workflow_id, status, assigned_to</code>", table_cell_style), Paragraph("Human review queue enforcing the L1 preparer sign-off gate.", table_cell_style)],
        [Paragraph("<code>audit_logs</code>", table_cell_bold), Paragraph("<code>id, actor_id, action, prev_hash, record_hash, payload</code>", table_cell_style), Paragraph("Cryptographically linked append-only chain. Mutation is rejected by ORM.", table_cell_style)]
    ]
    t_entities = Table(entity_data, colWidths=[100, 210, 214])
    t_entities.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t_entities)
    story.append(Spacer(1, 14))

    # =========================================================
    # SECTION 5: THE 12-DEPARTMENT AGENT CATALOG
    # =========================================================
    story.extend(make_section_header("05", "THE 12-DEPARTMENT AGENT CATALOG (RADIAL CONSTELLATION)", h1_style))
    
    story.append(Paragraph(
        "The agent architecture groups firm operations into 12 distinct, non-overlapping departments matching the central radial hub:",
        body_style
    ))

    dept_catalog = [
        ("01. Onboarding", "Letter sender (L3), ID check collector (L1), Client file setup (L2)", "Drafts engagement letters with fee terms & §7216 consent, gathers KYC IDs, and provisions standard client vault folders."),
        ("02. Documents", "Receipt chaser (L3), Statement collector (L1), Document filer (L2)", "Scans checklists, classifies uploads (W-2, 1099, Bank, GST), tokenizes PII, extracts fields, and files into standard folder trees."),
        ("03. Deadlines", "Filing date tracker (L2), Month-out reminder (L4), Notice reader (L1)", "Pure deterministic statutory calculation of tax/filing dates, weekend/holiday rolls, and parsing of IRS/Income Tax notices."),
        ("04. Bookkeeping", "Bank feed coder (L1), Query flagger & reconciler (L1)", "3-layer transaction categorization (rules -> client history -> LLM), bank-to-ledger matching (±5 day window), and staged journal entries."),
        ("05. Tax Returns", "Return drafter (L1), Prior-year matcher (L1), Review pack builder (L0)", "Maps verified extractions to tax workpapers, flags year-over-year anomalies, and validates OASDI caps & Additional Medicare tax."),
        ("06. Billing & WIP", "Invoice sender (L1/L3), Invoice chaser (L3)", "Computes monthly WIP invoices deterministically from engagement terms and drafts polite aging-bucket payment reminders."),
        ("07. Practice Ops", "Job status tracker (L4), Capacity planner (L0)", "Generates daily 'Morning Page' digest of due/stuck jobs and predicts staff hours against upcoming filing deadlines."),
        ("08. Knowledge", "Statutory research assistant (L0)", "DB-backed authoritative legal search ranked by statutory hierarchy (Statute > Reg > Guidance > SOP) with 'Not Found' fail-safe."),
        ("09. Client Comms", "Inbox triage & router (L2)", "Screens inbound emails for prompt injection, classifies message urgency, and routes directly to preparers or managers."),
        ("10. Risk & QC", "AI-use policy monitor (L2)", "Continuously audits model calls, blocks unconsented §7216 disclosures, flags prompt injection, and verifies audit hash-chains."),
        ("11. Advisory", "KPI & variance drafter (L1)", "Computes deterministic budget-vs-actual financial ratios and drafts narrative commentary for client board packs."),
        ("12. Audit Support", "PBC & sample tie-out (L1)", "Tracks Prepared-By-Client evidence lists, runs audit sampling calculations, and ties sample vouchers to source documents.")
    ]
    for d_num_title, d_agents, d_desc in dept_catalog:
        txt = f"• <b><font color='#0D9488'>{d_num_title}</font></b> (<i>{d_agents}</i>): {d_desc}"
        story.append(Paragraph(txt, bullet_style))
    story.append(Spacer(1, 14))

    # =========================================================
    # SECTION 6: IDEAS DISCOVERED IN-BETWEEN (THE PIVOTS)
    # =========================================================
    story.extend(make_section_header("06", "KEY EVOLUTION & IDEAS DISCOVERED IN-BETWEEN (THE PIVOTS)", h1_style))
    
    pivots = [
        ("Pivot 1: From Generic Dark Tabs to the SkillTree Radial Constellation UI",
         "The initial design featured standard horizontal tabs (Review, Calendar, Bookkeeping, Knowledge, Agents). "
         "The user strongly rejected this aesthetic. The platform was redesigned into a unified, single-page radial hub "
         "modeled on the 'SkillTree' concept: 12 glowing dendritic department spokes radiating from a central neural core, "
         "with bottom telemetry counters ('Yesterday'), live 'Waits For You' queue, append-only Agent Log, and documented workflows."),

        ("Pivot 2: The Two-Pane Bounding Box Review with Rapid Keyboard Flow",
         "Initial prototypes presented extracted text in plain tables. Human reviewers processing hundreds of W-2s found this slow. "
         "We implemented an interactive dual-pane view: the left pane renders document bounding boxes, while the right pane displays fields. "
         "Hovering a field illuminates the document box. Keyboard shortcuts (J/K for next/prev, V for reveal PII, A for approve, R for reject) "
         "allow preparers to clear documents in seconds."),

        ("Pivot 3: Correcting the 'EIN Checksum' Myth (Campus Prefix Rules)",
         "Initial code claimed to check an 'IRS EIN Checksum'. In reality, IRS Employer Identification Numbers have NO check digit algorithm. "
         "False assurance represents a serious professional malpractice risk. We replaced it with authoritative validation of the 2-digit "
         "IRS campus prefix table (IRS Publication 1635)."),

        ("Pivot 4: OASDI Wage Base Cap & Additional Medicare Tax Nuances",
         "A simplistic 6.2% and 1.45% tax check falsely flagged high-earning taxpayers. We updated the deterministic rules to enforce the "
         "statutory Social Security wage cap ($176,100 for 2025) and added the 0.9% Additional Medicare Tax threshold for wages above $200,000 (IRC §3101(b)(2))."),

        ("Pivot 5: Proximity-Based Date-Window Bank Reconciliation",
         "Reconciling bank feeds strictly by amount resulted in accidental cross-matches between unrelated equal-amount charges. "
         "We added a greedy assignment algorithm using a configurable ±5 day window sorted by smallest date difference, eliminating false reconciliations."),

        ("Pivot 6: Statutory Holiday & DC Emancipation Day Handling",
         "Calendar math that only checked Saturdays and Sundays failed IRS tax deadlines. Under IRC §7503, holidays in the District of Columbia "
         "(such as Emancipation Day on April 16) extend tax filing deadlines nationwide. The engine now calculates federal and DC holidays, "
         "correctly rolling dates forward (e.g. 2022 tax year Form 1040 rolling from Saturday April 15 to Tuesday April 18, 2023)."),

        ("Pivot 7: Modulo-36 GSTIN Checksum & Multi-Slab Verification (India Pack)",
         "Implemented the official GSTN Modulo-36 check-digit algorithm over the first 14 alphanumeric characters of a GSTIN. "
         "Additionally, added mathematical checks enforcing allowed statutory GST rate slabs (0%, 0.25%, 3%, 5%, 12%, 18%, 28%).")
    ]
    for p_name, p_desc in pivots:
        story.append(make_callout(p_name, p_desc, callout_title, callout_body, color_hex="#7C3AED", bg_hex="#F5F3FF"))
        story.append(Spacer(1, 6))
    story.append(Spacer(1, 10))

    # =========================================================
    # SECTION 7: BEST ALTERNATIVES & ARCHITECTURAL TRADE-OFFS
    # =========================================================
    story.extend(make_section_header("07", "BEST ALTERNATIVES & TRADE-OFF ANALYSIS", h1_style))
    
    tradeoffs_data = [
        [Paragraph("<b>Component</b>", table_header_style), Paragraph("<b>Current Architecture</b>", table_header_style), Paragraph("<b>Alternative Approaches Considered</b>", table_header_style), Paragraph("<b>Trade-Off Analysis & Recommendation</b>", table_header_style)],
        [
            Paragraph("<b>Workflow Engine</b>", table_cell_bold),
            Paragraph("Resumable State Machine in FastAPI + SQLite/Postgres checkpointing", table_cell_style),
            Paragraph("1. Temporal.io<br/>2. Celery + Redis<br/>3. AWS Step Functions", table_cell_style),
            Paragraph("<b>Verdict:</b> Current engine is zero-dependency and rapid for local testing. In enterprise scale, <b>Temporal</b> is the industry gold standard for durable timers, signals, and saga rollback.", table_cell_style)
        ],
        [
            Paragraph("<b>Document AI / OCR</b>", table_cell_bold),
            Paragraph("Modular schema extraction layer with Mock / Azure Doc Intelligence", table_cell_style),
            Paragraph("1. AWS Textract<br/>2. Google Cloud DocAI<br/>3. Self-hosted LayoutLMv3", table_cell_style),
            Paragraph("<b>Verdict:</b> Managed cloud Document AI services are optimal for tax forms if BAA & Zero-Retention agreements exist. Self-hosted LayoutLM avoids third-party §7216 disclosure entirely.", table_cell_style)
        ],
        [
            Paragraph("<b>Knowledge Storage</b>", table_cell_bold),
            Paragraph("Persistent SQL Knowledge sources with rank-ordered statutory filtering", table_cell_style),
            Paragraph("1. PostgreSQL pgvector<br/>2. Pinecone / Qdrant<br/>3. Pure BM25 keyword search", table_cell_style),
            Paragraph("<b>Verdict:</b> Pure vector search hallucinates non-binding commentary. <b>Hybrid Search</b> (pgvector + BM25) with strict metadata filters for Effective Date and Authority Rank is the optimal path.", table_cell_style)
        ],
        [
            Paragraph("<b>Tenant Isolation</b>", table_cell_bold),
            Paragraph("Shared DB with <code>tenant_id</code> on all tables & Auth context", table_cell_style),
            Paragraph("1. Postgres Row-Level Security (RLS)<br/>2. Schema-per-tenant<br/>3. DB-per-tenant", table_cell_style),
            Paragraph("<b>Verdict:</b> For SaaS deployment, <b>Postgres RLS</b> provides guaranteed kernel-level isolation without the administrative overhead of hundreds of distinct databases.", table_cell_style)
        ]
    ]
    t_trade = Table(tradeoffs_data, colWidths=[80, 130, 140, 174])
    t_trade.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t_trade)
    story.append(Spacer(1, 14))

    # =========================================================
    # SECTION 8: FUTURE MODIFICATIONS & PRODUCTION ROADMAP
    # =========================================================
    story.extend(make_section_header("08", "FUTURE MODIFICATIONS & STRATEGIC PRODUCTION ROADMAP", h1_style))
    
    roadmap_items = [
        ("Phase 1: Ingestion & Verification Pilot (Immediate Next Steps)", [
            "Connect live cloud Document AI (Azure Document Intelligence or AWS Textract) behind the OCR activity interface.",
            "Integrate production Azure OpenAI endpoint with signed Zero Data Retention (ZDR) and BAA agreements.",
            "Deploy S3-compatible encrypted cloud storage for original PDF archives with time-limited presigned URLs."
        ]),
        ("Phase 2: Live ERP & Practice Management Connectors", [
            "QuickBooks Online & Xero OAuth 2.0 Webhook integration for real-time bank feed ingestion.",
            "TallyPrime on-premises XML / ODBC local bridge agent for Indian private limited clients.",
            "Bi-directional task synchronization with TaxDome, Karbon, and Canopy practice management APIs."
        ]),
        ("Phase 3: Mobile Native Companion (One-Touch Partner Approvals)", [
            "React Native / Flutter mobile app for managing partners to review queued workpapers and approve staged ledger entries from their phones using biometric authentication (FaceID/TouchID).",
            "Push notification triggers for urgent tax notices (IRS CP2000 or GST DRC-01 notices)."
        ]),
        ("Phase 4: Autonomous Exception Learning & Fine-Grained Escalation", [
            "Learn client-specific chart of accounts patterns automatically from historical human overrides in the review queue.",
            "Gradually promote high-performing categorizers from L1 to L2 after passing 500+ shadow-mode reconciliations with 0 critical errors."
        ]),
        ("Phase 5: Enterprise Multi-Firm Scale & SOC-2 Certification", [
            "Transition database to Amazon Aurora PostgreSQL with Row-Level Security (RLS) policies.",
            "External penetration testing, prompt-injection red-teaming, and SOC-2 Type II attestation for CPA enterprise sales."
        ])
    ]
    for ph_title, ph_bullets in roadmap_items:
        story.append(Paragraph(f"<b><font color='#0D9488'>{ph_title}</font></b>", h2_style))
        for b_item in ph_bullets:
            story.append(Paragraph(f"• {b_item}", bullet_style))
        story.append(Spacer(1, 4))
    story.append(Spacer(1, 10))

    # Concluding Callout
    story.append(make_callout(
        "Summary & Next Engineering Milestone",
        "The platform foundation is fully established with 18 automated tests passing across the Policy Engine, PII Vault, "
        "Deterministic Tax Calculators, Staged Bookkeeping Reconciler, and the Radial Constellation Dashboard. "
        "The system is hosted live and ready for pilot document ingestion and integration testing.",
        callout_title, callout_body, color_hex="#1E3A8A", bg_hex="#EFF6FF"
    ))

    # Build the PDF using NumberedCanvas
    doc.build(story, canvasmaker=NumberedCanvas)
    
    # Also copy to public directory for direct browser download
    os.makedirs(os.path.dirname(PUBLIC_COPY_PATH), exist_ok=True)
    shutil.copyfile(PDF_OUTPUT_PATH, PUBLIC_COPY_PATH)
    print(f"Generated PDF successfully at:\n1. {PDF_OUTPUT_PATH}\n2. {PUBLIC_COPY_PATH}")

if __name__ == "__main__":
    build_pdf()
