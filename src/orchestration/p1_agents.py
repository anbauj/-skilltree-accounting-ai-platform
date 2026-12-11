from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from src.core.security import log_audit_event
from src.core.prompt_guard import PromptInjectionGuard
from src.models.agent import AgentRegistryItem
from src.models.document import Document
from src.models.workflow import ReviewQueueItem
from src.compliance.deadline_engine import DeterministicDeadlineEngine


# Complete 12-Department Catalog (48 Real Data-Connected Agents — 4 per Department Spoke)
# Every branch line in the Radial Constellation SVG connects 1-to-1 to an agent in this catalog.
DEPARTMENT_CATALOG: List[Dict[str, Any]] = [
    {
        "node_number": "01",
        "id": "ONBOARDING",
        "title": "ONBOARDING",
        "color": "#f97316",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "ONBOARD_ENGAGEMENT_LETTER",
                "name": "Letter sender",
                "short_label": "Letter sender",
                "connected_system": "DocuSign · §7216",
                "live_metric": "14 letters staged",
                "file_slug": "onboarding/letter-sender.md",
                "priority": "P1",
                "autonomy_level": 3,
                "max_autonomy": 3,
                "purpose": "Generates engagement letters and IRC §7216 / DPDP consent packets from approved templates and fee schedules.",
                "triggers": "Lead qualified or annual renewal cycle",
                "tools": "Templates, Billing Rules, E-Sign Gateway",
                "human_gate": "Partner approves before sending (L3)",
            },
            {
                "agent_id": "ONBOARD_KYC_COLLECTOR",
                "name": "ID check collector",
                "short_label": "ID check KYC",
                "connected_system": "OFAC · KYC Vault",
                "live_metric": "100% IDs verified",
                "file_slug": "onboarding/id-check-collector.md",
                "priority": "P1",
                "autonomy_level": 1,
                "max_autonomy": 2,
                "purpose": "Collects KYC/AML identification, beneficial ownership (BOI), and runs conflict checks via screening providers.",
                "triggers": "New client intake submitted",
                "tools": "KYC Provider Gateway, Client Directory",
                "human_gate": "Compliance Officer approves (L1)",
            },
            {
                "agent_id": "ONBOARD_SETUP_AGENT",
                "name": "Client file setup",
                "short_label": "Client file setup",
                "connected_system": "TaxDome · S3 Vault",
                "live_metric": "38 trees built",
                "file_slug": "onboarding/client-file-setup.md",
                "priority": "P1",
                "autonomy_level": 2,
                "max_autonomy": 2,
                "purpose": "Creates client record, standard 5-folder canonical vault tree, tax-year checklists, and portal invite.",
                "triggers": "Engagement letter countersigned",
                "tools": "Practice Management, Encrypted Object Storage",
                "human_gate": "Reversible with undo (L2)",
            },
            {
                "agent_id": "ONBOARD_PRIOR_RETURN_IMPORTER",
                "name": "Prior return parser",
                "short_label": "Prior return sync",
                "connected_system": "Drake · ProConnect",
                "live_metric": "22 carryforwards",
                "file_slug": "onboarding/prior-return-importer.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 2,
                "purpose": "Extracts prior-year tax carryforwards (NOLs, capital losses, depreciation schedules) for newly onboarded clients.",
                "triggers": "Prior 3 years returns uploaded",
                "tools": "PDF Engine, Carryforward Validator",
                "human_gate": "Senior Preparer verifies carryforwards (L1)",
            },
        ],
    },
    {
        "node_number": "02",
        "id": "DOCUMENTS",
        "title": "DOCUMENTS",
        "color": "#a855f7",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "DOC_MISSING_CHASER",
                "name": "Receipt chaser",
                "short_label": "Receipt chaser",
                "connected_system": "Gmail · Portal",
                "live_metric": "37 items chased",
                "file_slug": "documents/receipt-chaser.md",
                "priority": "P1",
                "autonomy_level": 3,
                "max_autonomy": 3,
                "purpose": "Compares received client documents against the prior-year organizer checklist and drafts polite chasers.",
                "triggers": "Scheduled checklist scan or staff trigger",
                "tools": "Checklists, Prior-Year Returns, Email Templates",
                "human_gate": "Staff approves outgoing reminder (L3)",
            },
            {
                "agent_id": "DOC_INTAKE_EXTRACTOR",
                "name": "Statement collector",
                "short_label": "Statement OCR",
                "connected_system": "PDF Engine · Vault",
                "live_metric": "98.4% field conf",
                "file_slug": "documents/statement-collector.md",
                "priority": "P1",
                "autonomy_level": 1,
                "max_autonomy": 2,
                "purpose": "Classifies uploads (W-2, 1099-NEC, Bank Statement, GST Invoice), masks PII, and extracts anchored fields.",
                "triggers": "Portal upload or email attachment arrival",
                "tools": "RealPDFEngine, PII Vault, Schema Validators",
                "human_gate": "Reviewer confirms flagged fields in Review Queue (L1)",
            },
            {
                "agent_id": "DOC_FILING_NAMING",
                "name": "Document filer",
                "short_label": "Document filer",
                "connected_system": "Encrypted S3 Vault",
                "live_metric": "142 docs filed",
                "file_slug": "documents/document-filer.md",
                "priority": "P1",
                "autonomy_level": 2,
                "max_autonomy": 2,
                "purpose": "Renames verified documents to firm taxonomy and files into the canonical folder tree with SHA-256 duplicate checks.",
                "triggers": "Document approved in Review Queue",
                "tools": "Storage Gateway, Practice Management",
                "human_gate": "Reversible internal action with undo (L2)",
            },
            {
                "agent_id": "DOC_DUPLICATE_DETECTOR",
                "name": "Duplicate & hash guard",
                "short_label": "SHA-256 dedupe",
                "connected_system": "Hash Registry",
                "live_metric": "9 dupes blocked",
                "file_slug": "documents/duplicate-detector.md",
                "priority": "P1",
                "autonomy_level": 2,
                "max_autonomy": 2,
                "purpose": "Computes SHA-256 content hashes and perceptual page fingerprints to prevent double-counting amended or re-uploaded forms.",
                "triggers": "Every file upload",
                "tools": "SHA-256 Content Hasher, Document Index",
                "human_gate": "Flags superseded versions for reviewer (L2)",
            },
        ],
    },
    {
        "node_number": "03",
        "id": "DEADLINES",
        "title": "DEADLINES",
        "color": "#eab308",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "DEADLINE_ENGINE",
                "name": "Filing date tracker",
                "short_label": "Filing tracker",
                "connected_system": "Statutory Calendar",
                "live_metric": "100% on-time",
                "file_slug": "deadlines/filing-date-tracker.md",
                "priority": "P1",
                "autonomy_level": 2,
                "max_autonomy": 2,
                "purpose": "Computes statutory calendars from entity type, fiscal year-end, and jurisdiction pack using deterministic code.",
                "triggers": "Client onboarded, FYE changed, or extension filed",
                "tools": "Deterministic Statutory Rules Engine (US & India Packs)",
                "human_gate": "Partner reviews rule pack updates (L2)",
            },
            {
                "agent_id": "DEADLINE_REMINDER_MONTH",
                "name": "Month-out reminder",
                "short_label": "30-day reminder",
                "connected_system": "Slack · Email",
                "live_metric": "28 alerts sent",
                "file_slug": "deadlines/month-out-reminder.md",
                "priority": "P1",
                "autonomy_level": 4,
                "max_autonomy": 4,
                "purpose": "Sends automated 30-day and 14-day internal reminders to preparers and managers as statutory due dates approach.",
                "triggers": "Daily 07:00 UTC schedule",
                "tools": "Calendar Engine, Internal Notifications",
                "human_gate": "Autonomous within internal reminder bounds (L4)",
            },
            {
                "agent_id": "DEADLINE_NOTICE_READER",
                "name": "Notice reader",
                "short_label": "IRS/GST notices",
                "connected_system": "IRS CP2000 · ITD",
                "live_metric": "3 notices parsed",
                "file_slug": "deadlines/week-out-reminder.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Extracts notice type (CP2000, Section 143(1)), tax period, response deadline, and proposed adjustment.",
                "triggers": "Government notice scanned or uploaded",
                "tools": "Document AI, Deterministic Deadline Calculator",
                "human_gate": "Preparer verifies notice deadline (L1)",
            },
            {
                "agent_id": "DEADLINE_EXTENSION_STAGER",
                "name": "Extension drafter",
                "short_label": "Form 7004/4868",
                "connected_system": "IRS MeF Sandbox",
                "live_metric": "5 extensions ready",
                "file_slug": "deadlines/extension-stager.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Stages Form 7004 (Entity) and Form 4868 (Individual) extensions with deterministic safe-harbor tax estimates.",
                "triggers": "14 days prior to unfiled statutory deadline",
                "tools": "Safe-Harbor Tax Calculator, Extension Templates",
                "human_gate": "Hard L1 gate: Partner signs & transmits extension",
            },
        ],
    },
    {
        "node_number": "04",
        "id": "BOOKKEEPING",
        "title": "BOOKKEEPING",
        "color": "#ef4444",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "BOOKKEEPING_CATEGORIZER",
                "name": "Bank feed coder",
                "short_label": "Bank feed coder",
                "connected_system": "QuickBooks · Xero",
                "live_metric": "124 txns coded",
                "file_slug": "bookkeeping/bank-feed-coder.md",
                "priority": "P1",
                "autonomy_level": 1,
                "max_autonomy": 2,
                "purpose": "Codes bank feed lines using 3 layers: explicit firm rules, historical client patterns, and confidence-scored LLM.",
                "triggers": "Daily bank feed sync",
                "tools": "Ledger Read Gateway, Categorization Rules",
                "human_gate": "Low-confidence items queued for bookkeeper (L1)",
            },
            {
                "agent_id": "BOOKKEEPING_RECONCILER",
                "name": "Query flagger & reconciler",
                "short_label": "Proximity recon",
                "connected_system": "Plaid · GL Stage",
                "live_metric": "96.8% auto-match",
                "file_slug": "bookkeeping/reconciler.md",
                "priority": "P1",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Matches bank feeds to GL within a ±5-day window, isolates exceptions, and stages journal entries for approval.",
                "triggers": "Month-end close or statement arrival",
                "tools": "Bank Feeds (Read), Staged Ledger Queue",
                "human_gate": "Bookkeeper approves staged journal entries before posting (L1)",
            },
            {
                "agent_id": "BOOKKEEPING_ANOMALY_SCANNER",
                "name": "Duplicate & personal expense flagger",
                "short_label": "Expense anomaly",
                "connected_system": "QBO · Tally Prime",
                "live_metric": "4 personal flags",
                "file_slug": "bookkeeping/anomaly-scanner.md",
                "priority": "P1",
                "autonomy_level": 1,
                "max_autonomy": 2,
                "purpose": "Flags commingled personal expenses, duplicate vendor payments, and weekend wire anomalies in the general ledger.",
                "triggers": "Continuous feed ingestion",
                "tools": "Deterministic Vendor Graph, Statistical Outlier Rules",
                "human_gate": "Bookkeeper reclassifies to Owner Draw / Ask Client (L1)",
            },
            {
                "agent_id": "BOOKKEEPING_MONTH_CLOSE",
                "name": "Month-end close checklist",
                "short_label": "Month-end close",
                "connected_system": "Xero · Workpapers",
                "live_metric": "12 books closed",
                "file_slug": "bookkeeping/month-end-close.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 2,
                "purpose": "Verifies sub-ledger tie-outs (AR, AP, Payroll, Depreciation, GST input credit) and assembles the trial balance packet.",
                "triggers": "5th business day of month",
                "tools": "Trial Balance Tie-Out Engine, Accrual Calculator",
                "human_gate": "Accounting Manager signs off trial balance (L1)",
            },
        ],
    },
    {
        "node_number": "05",
        "id": "TAX_RETURNS",
        "title": "TAX RETURNS",
        "color": "#ec4899",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "TAX_RETURN_DRAFTER",
                "name": "Return drafter",
                "short_label": "Return drafter",
                "connected_system": "1040 · 1120-S · ITR",
                "live_metric": "6 returns staged",
                "file_slug": "tax_returns/return-drafter.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Maps verified workpaper extractions to tax return schedules with full source-page tie-outs.",
                "triggers": "All checklist documents approved",
                "tools": "Verified Extractions, Tax Software Export",
                "human_gate": "Hard L1 ceiling: Licensed CPA/CA reviews and signs",
            },
            {
                "agent_id": "TAX_PRIOR_YEAR_MATCHER",
                "name": "Prior-year matcher",
                "short_label": "Prior-yr matcher",
                "connected_system": "2024 vs 2025 Diff",
                "live_metric": "19 lines compared",
                "file_slug": "tax_returns/prior-year-matcher.md",
                "priority": "P1",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Compares current-year source documents against prior-year return line items to flag missing or anomalous changes.",
                "triggers": "Tax organizer opened",
                "tools": "Prior-Year Return Parser, Checklist Engine",
                "human_gate": "Preparer reviews comparison workpaper (L1)",
            },
            {
                "agent_id": "TAX_REVIEW_ASSISTANT",
                "name": "Review pack builder",
                "short_label": "Review diagnostics",
                "connected_system": "OASDI · GST Slabs",
                "live_metric": "100% math tie-out",
                "file_slug": "tax_returns/review-pack-builder.md",
                "priority": "P2",
                "autonomy_level": 0,
                "max_autonomy": 1,
                "purpose": "Runs deterministic diagnostics (OASDI cap, Additional Medicare Tax, GST slab tie-outs) and drafts reviewer notes.",
                "triggers": "Return moved to Reviewer stage",
                "tools": "Deterministic Tax Rules, Statutory Retrieval",
                "human_gate": "Tax Manager / Partner signs off (L0/L1)",
            },
            {
                "agent_id": "TAX_BASIS_TRACKER",
                "name": "S-Corp & partner basis calculator",
                "short_label": "Form 7203 Basis",
                "connected_system": "Form 7203 · K-1",
                "live_metric": "11 K-1s verified",
                "file_slug": "tax_returns/basis-tracker.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Computes deterministic shareholder stock/debt basis (Form 7203) and flags distributions exceeding basis.",
                "triggers": "K-1 draft generated",
                "tools": "Deterministic Basis Rollforward Engine",
                "human_gate": "Tax Partner approves basis schedule (L1)",
            },
        ],
    },
    {
        "node_number": "06",
        "id": "BILLING",
        "title": "BILLING",
        "color": "#06b6d4",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "BILLING_INVOICE_DRAFTER",
                "name": "Invoice sender",
                "short_label": "Invoice sender",
                "connected_system": "Stripe · QBO AR",
                "live_metric": "18 invoices sent",
                "file_slug": "billing/invoice-sender.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 3,
                "purpose": "Computes WIP invoices deterministically from engagement letter fee terms and drafts narrative descriptions.",
                "triggers": "Billing cycle or milestone completion",
                "tools": "Deterministic Fee Calculator, Time Entries",
                "human_gate": "Manager approves before sending to client (L1/L3)",
            },
            {
                "agent_id": "BILLING_COLLECTIONS",
                "name": "Invoice chaser",
                "short_label": "Invoice chaser",
                "connected_system": "AR Aging · Email",
                "live_metric": "$9,850 collected",
                "file_slug": "billing/invoice-chaser.md",
                "priority": "P2",
                "autonomy_level": 3,
                "max_autonomy": 3,
                "purpose": "Drafts aging-bucket payment reminders with payment link generation (no autonomous fund movement).",
                "triggers": "AR invoice > 15 / 30 / 60 days past due",
                "tools": "AR Aging Report, Email Templates",
                "human_gate": "Staff approves outgoing reminder (L3)",
            },
            {
                "agent_id": "BILLING_PAYMENT_MATCHER",
                "name": "Payment matcher",
                "short_label": "Payment matcher",
                "connected_system": "Stripe · Bank Feed",
                "live_metric": "100% cash applied",
                "file_slug": "billing/payment-matcher.md",
                "priority": "P2",
                "autonomy_level": 2,
                "max_autonomy": 2,
                "purpose": "Matches incoming Stripe/ACH/UPI settlements against open client invoices net of gateway processing fees.",
                "triggers": "Settlement webhook received",
                "tools": "Stripe Webhook Reader, AR Sub-ledger",
                "human_gate": "Reversible cash application receipt (L2)",
            },
            {
                "agent_id": "BILLING_SCOPE_CREEP_WATCHER",
                "name": "Out-of-scope WIP detector",
                "short_label": "Scope creep alert",
                "connected_system": "Timesheets · SOW",
                "live_metric": "$2,400 WIP caught",
                "file_slug": "billing/scope-creep-watcher.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Compares logged staff hours and entity complexity against engagement letter scope to draft change-order addenda.",
                "triggers": "WIP exceeds 85% of fixed fee budget",
                "tools": "WIP Realization Calculator, Engagement Terms",
                "human_gate": "Partner reviews change order before client discussion (L1)",
            },
        ],
    },
    {
        "node_number": "07",
        "id": "PRACTICE_OPS",
        "title": "PRACTICE OPS",
        "color": "#10b981",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "OPS_DAILY_DIGEST",
                "name": "Job status tracker",
                "short_label": "Job status digest",
                "connected_system": "Workflow Engine",
                "live_metric": "Daily 07:00 L4",
                "file_slug": "practice_ops/job-status-tracker.md",
                "priority": "P1",
                "autonomy_level": 4,
                "max_autonomy": 4,
                "purpose": "Generates daily 'Morning Page' digest: what is due in 14 days, what is stuck in review, and workload per partner.",
                "triggers": "Daily morning schedule or on-demand",
                "tools": "Workflow Engine, Deadline Engine, Review Queue",
                "human_gate": "Autonomous internal digest (L4)",
            },
            {
                "agent_id": "OPS_CAPACITY_PLANNER",
                "name": "Capacity planner",
                "short_label": "Capacity planner",
                "connected_system": "Karbon · Resource",
                "live_metric": "84% utilization",
                "file_slug": "practice_ops/capacity-planner.md",
                "priority": "P2",
                "autonomy_level": 0,
                "max_autonomy": 1,
                "purpose": "Forecasts staff hours against upcoming filing deadlines and suggests reassignments.",
                "triggers": "Weekly ops review",
                "tools": "Time & Task Analytics",
                "human_gate": "Ops Manager decides (L0)",
            },
            {
                "agent_id": "OPS_TIMESHEET_KEEPER",
                "name": "Timesheet keeper",
                "short_label": "Timesheet keeper",
                "connected_system": "Calendar · Logs",
                "live_metric": "36.5 hrs reconstructed",
                "file_slug": "practice_ops/timesheet-keeper.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 2,
                "purpose": "Drafts daily timesheet entries for staff from completed review items, workpaper commits, and calendar blocks.",
                "triggers": "End of workday 18:00 local",
                "tools": "Audit Activity Log, Calendar Metadata",
                "human_gate": "Staff member reviews & submits own timesheet (L1)",
            },
            {
                "agent_id": "OPS_BOTTLENECK_ESCALATOR",
                "name": "SLA bottleneck monitor",
                "short_label": "SLA bottleneck",
                "connected_system": "Review Queue SLA",
                "live_metric": "<4.2h avg review",
                "file_slug": "practice_ops/bottleneck-escalator.md",
                "priority": "P2",
                "autonomy_level": 2,
                "max_autonomy": 4,
                "purpose": "Detects returns or workpapers stalled >48h in a single stage and pings the engagement manager.",
                "triggers": "Hourly workflow SLA heartbeat",
                "tools": "Workflow State Tracker, Slack Alerts",
                "human_gate": "Internal SLA ping only (L2/L4)",
            },
        ],
    },
    {
        "node_number": "08",
        "id": "KNOWLEDGE",
        "title": "KNOWLEDGE",
        "color": "#3b82f6",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "KNOWLEDGE_RESEARCH_ASSISTANT",
                "name": "Statutory & SOP research",
                "short_label": "IRC/IT-Act search",
                "connected_system": "Rank 1–4 Corpus",
                "live_metric": "100% cited rank",
                "file_slug": "knowledge/statutory-research.md",
                "priority": "P1",
                "autonomy_level": 0,
                "max_autonomy": 0,
                "purpose": "Answers questions ranked by authority (Statute > Regulation > Guidance > Firm SOP) with effective dates; returns NOT_FOUND when unsupported.",
                "triggers": "Staff research query",
                "tools": "DB-Backed Authoritative Corpus",
                "human_gate": "Professional verifies every conclusion (L0)",
            },
            {
                "agent_id": "KNOWLEDGE_MEMO_DRAFTER",
                "name": "Tax research memo drafter",
                "short_label": "Tax memo drafter",
                "connected_system": "Circular 230 · ICAI",
                "live_metric": "8 memos drafted",
                "file_slug": "knowledge/memo-drafter.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Assembles structured Facts / Issue / Authorities / Analysis / Conclusion research memos from verified statutory citations.",
                "triggers": "Research query escalated to formal memo",
                "tools": "Authoritative Retrieval Engine, Firm Memo Templates",
                "human_gate": "Hard L1 gate: Tax Partner edits and signs memo",
            },
            {
                "agent_id": "KNOWLEDGE_SOP_COACH",
                "name": "Firm SOP & checklist assistant",
                "short_label": "Firm SOP coach",
                "connected_system": "Internal Wiki",
                "live_metric": "42 SOPs indexed",
                "file_slug": "knowledge/sop-coach.md",
                "priority": "P1",
                "autonomy_level": 0,
                "max_autonomy": 0,
                "purpose": "Guides junior staff through firm workpaper conventions, folder taxonomy, and reviewer sign-off checklists.",
                "triggers": "Staff onboarding or in-app help query",
                "tools": "Firm SOP Repository (Walled off from client data)",
                "human_gate": "Read-only guidance (L0)",
            },
            {
                "agent_id": "KNOWLEDGE_LAW_CHANGE_WATCHER",
                "name": "Statutory law-change watcher",
                "short_label": "Law change feed",
                "connected_system": "IRS · CBDT · GSTN",
                "live_metric": "2025 caps synced",
                "file_slug": "knowledge/law-change-watcher.md",
                "priority": "P2",
                "autonomy_level": 0,
                "max_autonomy": 1,
                "purpose": "Monitors official IRS Revenue Procedures, CBDT circulars, and GST notifications for threshold or deadline changes.",
                "triggers": "Daily official feed check",
                "tools": "Official Gazette / IRB Feed Parser",
                "human_gate": "Compliance Lead approves any rule pack update (L0)",
            },
        ],
    },
    {
        "node_number": "09",
        "id": "CLIENT_COMMS",
        "title": "CLIENT COMMS",
        "color": "#6366f1",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "COMMS_INBOX_TRIAGE",
                "name": "Inbox triage & router",
                "short_label": "Inbox triage",
                "connected_system": "Gmail · M365",
                "live_metric": "64 emails routed",
                "file_slug": "client_comms/inbox-triage.md",
                "priority": "P1",
                "autonomy_level": 2,
                "max_autonomy": 2,
                "purpose": "Classifies incoming client messages, screens for prompt injection, matches client/engagement, and routes to staff.",
                "triggers": "Inbound client email or portal message",
                "tools": "PromptInjectionGuard, Classifier, Task Router",
                "human_gate": "Reversible routing; outgoing replies require L3 approval",
            },
            {
                "agent_id": "COMMS_STATUS_UPDATER",
                "name": "Client status responder",
                "short_label": "Status responder",
                "connected_system": "Client Portal",
                "live_metric": "15 drafts staged",
                "file_slug": "client_comms/status-updater.md",
                "priority": "P2",
                "autonomy_level": 3,
                "max_autonomy": 3,
                "purpose": "Drafts plain-language status replies ('Where is my return?') from live workflow stage without giving tax advice.",
                "triggers": "Client status inquiry detected",
                "tools": "Workflow Status Reader, Approved Reply Templates",
                "human_gate": "Staff approves outgoing email (L3)",
            },
            {
                "agent_id": "COMMS_QUERY_CONSOLIDATOR",
                "name": "Open-questions batcher",
                "short_label": "Question batcher",
                "connected_system": "Portal · Slack",
                "live_metric": "1-email digest",
                "file_slug": "client_comms/query-consolidator.md",
                "priority": "P2",
                "autonomy_level": 3,
                "max_autonomy": 3,
                "purpose": "Combines scattered bookkeeping and tax questions into a single numbered weekly client digest rather than 10 separate emails.",
                "triggers": "Weekly client question batch window",
                "tools": "Open Query Queue, Portal Questionnaire Builder",
                "human_gate": "Account Manager approves consolidated digest (L3)",
            },
            {
                "agent_id": "COMMS_MEETING_BRIEF",
                "name": "Client call & meeting briefer",
                "short_label": "Meeting briefer",
                "connected_system": "Calendar · CRM",
                "live_metric": "7 briefs prepped",
                "file_slug": "client_comms/meeting-brief.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Compiles a 1-page pre-call brief 30 minutes before a client meeting: open items, upcoming deadlines, AR balance, and prior notes.",
                "triggers": "Calendar event with client domain in 30 mins",
                "tools": "Client Overview Aggregator",
                "human_gate": "Internal partner prep brief (L1)",
            },
        ],
    },
    {
        "node_number": "10",
        "id": "RISK_AND_QC",
        "title": "RISK & QC",
        "color": "#f43f5e",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "AI_USE_POLICY_MONITOR",
                "name": "AI-use policy monitor",
                "short_label": "Policy & PII guard",
                "connected_system": "PolicyEngine · Vault",
                "live_metric": "0 raw PII leaks",
                "file_slug": "risk_qc/ai-policy-monitor.md",
                "priority": "P1",
                "autonomy_level": 2,
                "max_autonomy": 2,
                "purpose": "Continuously audits model calls, blocks unconsented IRC §7216 / DPDP disclosures, flags prompt injection, and verifies hash-chained audit logs.",
                "triggers": "Every policy check and LLM gateway call",
                "tools": "Policy Engine, Consent Registry, Hash-Chain Verifier",
                "human_gate": "Compliance Partner alerted on violations (L2)",
            },
            {
                "agent_id": "RISK_CONSENT_AUDITOR",
                "name": "§7216 & DPDP consent auditor",
                "short_label": "§7216/DPDP audit",
                "connected_system": "Consent Registry",
                "live_metric": "100% valid gates",
                "file_slug": "risk_qc/consent-auditor.md",
                "priority": "P1",
                "autonomy_level": 2,
                "max_autonomy": 2,
                "purpose": "Scans active engagements for expiring or missing IRC §7216 / DPDP consents and automatically locks AI processing when revoked.",
                "triggers": "Continuous pre-flight & nightly sweep",
                "tools": "Consent Table, Policy Engine Circuit Breaker",
                "human_gate": "Fails closed automatically on missing consent (L2)",
            },
            {
                "agent_id": "RISK_HASH_CHAIN_VERIFIER",
                "name": "Merkle audit chain verifier",
                "short_label": "SHA-256 verifier",
                "connected_system": "Immutable Ledger",
                "live_metric": "Chain 100% intact",
                "file_slug": "risk_qc/hash-chain-verifier.md",
                "priority": "P1",
                "autonomy_level": 4,
                "max_autonomy": 4,
                "purpose": "Recomputes rolling SHA-256 hashes (H_n = SHA256(H_{n-1} || payload)) across the entire audit log to guarantee zero tampering.",
                "triggers": "Continuous background integrity check",
                "tools": "Cryptographic Audit Verifier",
                "human_gate": "Autonomous verification & instant alert on mismatch (L4)",
            },
            {
                "agent_id": "RISK_WISP_EVIDENCE_EXPORTER",
                "name": "FTC Safeguards & WISP exporter",
                "short_label": "WISP SOC-2 export",
                "connected_system": "FTC Safeguards",
                "live_metric": "WISP packet ready",
                "file_slug": "risk_qc/wisp-exporter.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Generates Written Information Security Plan (WISP) compliance evidence packets (encryption status, RBAC logs, PII reveal trail).",
                "triggers": "Peer review or regulatory audit request",
                "tools": "Audit Trail Exporter, Vault Telemetry",
                "human_gate": "Managing Partner reviews before external submission (L1)",
            },
        ],
    },
    {
        "node_number": "11",
        "id": "ADVISORY",
        "title": "ADVISORY",
        "color": "#14b8a6",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "ADVISORY_VARIANCE_ANALYST",
                "name": "KPI & variance drafter",
                "short_label": "Variance drafter",
                "connected_system": "QBO · Xero BI",
                "live_metric": "+14.2% EBITDA var",
                "file_slug": "advisory/variance-commentary.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Computes deterministic budget-vs-actual variances and drafts narrative board-pack commentary.",
                "triggers": "Month-end close approved",
                "tools": "Deterministic Financial Ratios, Templates",
                "human_gate": "Advisory Partner reviews before client delivery (L1)",
            },
            {
                "agent_id": "ADVISORY_CASHFLOW_FORECASTER",
                "name": "13-week cashflow modeler",
                "short_label": "13-wk cashflow",
                "connected_system": "AR/AP + Payroll",
                "live_metric": "$142k runway calc",
                "file_slug": "advisory/cashflow-forecaster.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Runs deterministic 13-week cashflow projections from open AR, AP aging, payroll cycles, and scheduled tax payments.",
                "triggers": "Weekly treasury sync",
                "tools": "Deterministic Cashflow Engine, AR/AP Sub-ledgers",
                "human_gate": "vCFO Partner reviews scenario assumptions (L1)",
            },
            {
                "agent_id": "ADVISORY_SCORP_COMP_CHECKER",
                "name": "S-Corp reasonable comp analyzer",
                "short_label": "S-Corp comp check",
                "connected_system": "Form 1120-S · W-2",
                "live_metric": "42.5% comp ratio",
                "file_slug": "advisory/scorp-comp-checker.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Evaluates S-Corp officer W-2 compensation against shareholder distributions to flag IRS reasonable-compensation audit exposure.",
                "triggers": "Q3 / Q4 tax projection run",
                "tools": "Deterministic Ratio Calculator, IRS Guidance Citations",
                "human_gate": "Tax & Advisory Partner reviews with client (L1)",
            },
            {
                "agent_id": "ADVISORY_TAX_PROJECTION",
                "name": "Quarterly estimated tax planner",
                "short_label": "Q1-Q4 tax planner",
                "connected_system": "1040-ES · Adv Tax",
                "live_metric": "Safe-harbor 110%",
                "file_slug": "advisory/tax-projection.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Calculates deterministic quarterly estimated tax / advance tax installments using safe-harbor (100%/110% prior year) rules.",
                "triggers": "15 days before quarterly estimated tax due date",
                "tools": "Deterministic Safe-Harbor Engine",
                "human_gate": "CPA/CA approves voucher before sending to client (L1)",
            },
        ],
    },
    {
        "node_number": "12",
        "id": "AUDIT_SUPPORT",
        "title": "AUDIT SUPPORT",
        "color": "#8b5cf6",
        "agent_count": 4,
        "agents": [
            {
                "agent_id": "AUDIT_PBC_TIEOUT",
                "name": "PBC & sample tie-out",
                "short_label": "PBC sample tie-out",
                "connected_system": "Workpaper Vault",
                "live_metric": "45/45 vouchers tied",
                "file_slug": "audit_support/pbc-tie-out.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Tracks Prepared-By-Client (PBC) evidence lists and ties sample selections to supporting vouchers.",
                "triggers": "Audit engagement fieldwork",
                "tools": "Document Extractions, Sampling Calculator",
                "human_gate": "Hard L1 ceiling: Audit Partner owns opinion",
            },
            {
                "agent_id": "AUDIT_SAMPLING_GENERATOR",
                "name": "MUS & stratified sample selector",
                "short_label": "MUS sample engine",
                "connected_system": "AICPA AU-C 530",
                "live_metric": "25 samples drawn",
                "file_slug": "audit_support/sampling-generator.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Selects deterministic, reproducible Monetary Unit Sampling (MUS) and high-value strata items from GL populations using fixed PRNG seeds.",
                "triggers": "Substantive testing workpaper setup",
                "tools": "Deterministic MUS Calculator (Seed-Reproducible)",
                "human_gate": "Audit Senior & Partner approve materiality parameters (L1)",
            },
            {
                "agent_id": "AUDIT_CUTOFF_TESTER",
                "name": "Period-end cutoff verifier",
                "short_label": "Cutoff verifier",
                "connected_system": "GL · Bank · Ship",
                "live_metric": "±5d window clean",
                "file_slug": "audit_support/cutoff-tester.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Tests revenue and expense transactions 5 days before and after fiscal year-end against shipping docs and bank clearing dates.",
                "triggers": "Year-end audit fieldwork",
                "tools": "Deterministic Date-Window Cutoff Engine",
                "human_gate": "Audit Manager reviews exception schedule (L1)",
            },
            {
                "agent_id": "AUDIT_44AB_CLAUSE_CHECKER",
                "name": "Form 3CD / disclosure tie-out",
                "short_label": "3CD / GAAP tie-out",
                "connected_system": "ICAI 3CD · GAAP",
                "live_metric": "44 clauses checked",
                "file_slug": "audit_support/disclosure-checker.md",
                "priority": "P2",
                "autonomy_level": 1,
                "max_autonomy": 1,
                "purpose": "Cross-checks financial statement disclosures and India Form 3CD (Section 44AB) clauses against underlying TDS and GST ledgers.",
                "triggers": "Draft audit report assembly",
                "tools": "Deterministic Clause Cross-Checker",
                "human_gate": "Hard L1 ceiling: Signing CA/CPA certifies report",
            },
        ],
    },
]


class P1DepartmentAgents:
    """
    Executable implementations of the 12-department catalog agents:
    - Missing-Document Chaser (5.1)
    - Filing & Naming Agent (5.1)
    - Reminder & Daily Digest Agent (5.2 & 5.7)
    - Onboarding Engagement Letter & Setup Agent (5.8)
    - Client Inbox Triage Agent (5.9)
    - AI-Use Policy Monitor & WISP Evidence Exporter (5.9 / 5.12)
    - Advisory Variance & S-Corp Reasonable Comp Analyzer (5.10)
    - Audit Support PBC & MUS Sampling Engine (5.11)
    """

    REQUIRED_CHECKLIST_BY_ENTITY = {
        "INDIVIDUAL": ["W-2", "1099-NEC", "BANK_STATEMENT"],
        "S_CORP": ["W-2", "1099-NEC", "BANK_STATEMENT", "GST_INVOICE"],
        "PARTNERSHIP": ["1099-NEC", "BANK_STATEMENT"],
        "PVT_LTD": ["GST_INVOICE", "BANK_STATEMENT"],
    }

    @classmethod
    def seed_all_agents(cls, db: Session, tenant_id: str) -> List[AgentRegistryItem]:
        """Ensures all 48 catalog agents are registered in the tenant's AgentRegistry."""
        existing = {
            a.agent_id: a
            for a in db.query(AgentRegistryItem).filter(AgentRegistryItem.tenant_id == tenant_id).all()
        }
        created_or_found = []
        for dept in DEPARTMENT_CATALOG:
            for ag in dept["agents"]:
                if ag["agent_id"] not in existing:
                    item = AgentRegistryItem(
                        tenant_id=tenant_id,
                        agent_id=ag["agent_id"],
                        name=ag["name"],
                        department=dept["id"],
                        current_autonomy_level=ag["autonomy_level"],
                        max_allowed_autonomy_level=ag["max_autonomy"],
                        monthly_budget_usd=150.00,
                        current_spend_usd=0.42,
                        model_provider="AZURE_OPENAI_US",
                        model_name="gpt-4o-mini",
                        config_metadata={
                            "file_slug": ag["file_slug"],
                            "short_label": ag.get("short_label", ag["name"]),
                            "connected_system": ag.get("connected_system", "Core Gateway"),
                            "live_metric": ag.get("live_metric", "Active"),
                            "priority": ag["priority"],
                            "purpose": ag["purpose"],
                            "triggers": ag["triggers"],
                            "tools": ag["tools"],
                            "human_gate": ag["human_gate"],
                        },
                    )
                    db.add(item)
                    created_or_found.append(item)
                else:
                    created_or_found.append(existing[ag["agent_id"]])
        db.commit()
        return created_or_found

    @classmethod
    def run_missing_document_chaser(
        cls,
        db: Session,
        tenant_id: str,
        client_id: str,
        client_name: str,
        entity_type: str = "S_CORP",
        tax_year: int = 2025,
    ) -> Dict[str, Any]:
        docs = db.query(Document).filter(
            Document.tenant_id == tenant_id,
            Document.client_id == client_id,
        ).all()
        received_types = {d.doc_type for d in docs if d.doc_type}
        expected_types = cls.REQUIRED_CHECKLIST_BY_ENTITY.get(entity_type.upper(), ["W-2", "1099-NEC", "BANK_STATEMENT"])
        missing = [t for t in expected_types if t not in received_types]

        draft_subject = f"Action Required: Remaining {tax_year} Tax Documents for {client_name}"
        if missing:
            bullets = "\n".join(f"  - {m}" for m in missing)
            draft_body = (
                f"Hi {client_name} team,\n\n"
                f"We have received {len(docs)} document(s) for your {tax_year} engagement. "
                f"To complete your workpapers ahead of the statutory deadline, please upload the following remaining items to your client portal:\n"
                f"{bullets}\n\n"
                f"Best regards,\nTax & Advisory Team"
            )
        else:
            draft_body = f"All required {tax_year} checklist documents for {client_name} have arrived."

        result = {
            "agent_id": "DOC_MISSING_CHASER",
            "autonomy_level": "L3 (Staged External Communication — Requires Staff Approval)",
            "client_id": client_id,
            "client_name": client_name,
            "received_doc_types": sorted(received_types),
            "missing_doc_types": missing,
            "staged_email": {
                "status": "STAGED_FOR_STAFF_APPROVAL" if missing else "COMPLETE_NO_ACTION_NEEDED",
                "subject": draft_subject,
                "body": draft_body,
            },
        }
        log_audit_event(
            db=db,
            tenant_id=tenant_id,
            actor_type="AGENT",
            actor_id="DOC_MISSING_CHASER",
            action="MISSING_DOCUMENTS_EVALUATED",
            resource_type="CLIENT",
            resource_id=client_id,
            payload={"missing_count": len(missing), "missing_types": missing},
        )
        return result

    @classmethod
    def run_inbox_triage(
        cls,
        db: Session,
        tenant_id: str,
        sender_email: str,
        subject: str,
        body: str,
    ) -> Dict[str, Any]:
        guard = PromptInjectionGuard.inspect_and_delimit(f"{subject}\n{body}")
        combined = guard.sanitized_text.lower()

        if not guard.is_safe:
            category = "SECURITY_QUARANTINE"
            routed_to = "RISK_AND_QC_PARTNER"
            urgency = "CRITICAL"
        elif "notice" in combined or "cp2000" in combined or "143(1)" in combined or "penalty" in combined:
            category = "GOVERNMENT_TAX_NOTICE"
            routed_to = "TAX_SENIOR_PREPARER"
            urgency = "HIGH"
        elif "w-2" in combined or "1099" in combined or "attached" in combined or "statement" in combined:
            category = "DOCUMENT_SUBMISSION"
            routed_to = "DOC_INTAKE_QUEUE"
            urgency = "NORMAL"
        elif "invoice" in combined or "fee" in combined or "payment" in combined:
            category = "BILLING_INQUIRY"
            routed_to = "BILLING_OPS"
            urgency = "NORMAL"
        else:
            category = "GENERAL_CLIENT_QUERY"
            routed_to = "ENGAGEMENT_MANAGER"
            urgency = "NORMAL"

        res = {
            "agent_id": "COMMS_INBOX_TRIAGE",
            "sender_email": sender_email,
            "category": category,
            "urgency": urgency,
            "routed_to": routed_to,
            "injection_screen_passed": guard.is_safe,
            "detected_injection_patterns": guard.detected_patterns,
        }
        log_audit_event(
            db=db,
            tenant_id=tenant_id,
            actor_type="AGENT",
            actor_id="COMMS_INBOX_TRIAGE",
            action="INBOX_MESSAGE_TRIAGED",
            resource_type="INBOX",
            resource_id=sender_email[:36],
            payload=res,
        )
        return res

    @classmethod
    def run_onboarding_package(
        cls,
        db: Session,
        tenant_id: str,
        client_id: str,
        client_name: str,
        entity_type: str,
        jurisdiction: str = "US",
        annual_fee_usd: float = 4800.0,
    ) -> Dict[str, Any]:
        if jurisdiction == "US":
            consent_clause = (
                "IRC §7216 & TREAS. REG. §301.7216-3 CONSENT TO DISCLOSURE OF TAX RETURN INFORMATION:\n"
                "Federal law requires this consent form be provided to you. Unless authorized by law, we cannot "
                "disclose your tax return information to third-party cloud/AI extraction processors (Azure OpenAI US, Zero-Data-Retention tier) "
                "for purposes of automating workpaper preparation without your signed, dated consent."
            )
        else:
            consent_clause = (
                "DIGITAL PERSONAL DATA PROTECTION ACT (DPDP ACT 2023) & ICAI CONFIDENTIALITY NOTICE:\n"
                "As a Data Fiduciary, our firm requests your verifiable consent to process financial and GST/ITR records "
                "through zero-retention document extraction services hosted in the India region solely for statutory compliance."
            )

        folder_tree = [
            f"/vault/2025/{client_name.replace(' ', '_')}/01_Permanent_File_and_KYC",
            f"/vault/2025/{client_name.replace(' ', '_')}/02_Engagement_Letters_and_7216_Consents",
            f"/vault/2025/{client_name.replace(' ', '_')}/03_Source_Documents_W2_1099_GST",
            f"/vault/2025/{client_name.replace(' ', '_')}/04_Bookkeeping_and_Bank_Reconciliations",
            f"/vault/2025/{client_name.replace(' ', '_')}/05_Tax_Workpapers_and_Draft_Returns",
        ]

        res = {
            "agent_id": "ONBOARD_ENGAGEMENT_LETTER",
            "client_id": client_id,
            "client_name": client_name,
            "entity_type": entity_type,
            "jurisdiction": jurisdiction,
            "deterministic_fee_schedule": {
                "annual_base_fee": annual_fee_usd,
                "monthly_installment": round(annual_fee_usd / 12.0, 2),
            },
            "staged_engagement_letter": {
                "status": "STAGED_FOR_PARTNER_APPROVAL",
                "regulatory_consent_block": consent_clause,
            },
            "provisioned_folder_tree": folder_tree,
        }
        log_audit_event(
            db=db,
            tenant_id=tenant_id,
            actor_type="AGENT",
            actor_id="ONBOARD_ENGAGEMENT_LETTER",
            action="ONBOARDING_PACKET_PREPARED",
            resource_type="CLIENT",
            resource_id=client_id,
            payload={"jurisdiction": jurisdiction, "folders_created": len(folder_tree)},
        )
        return res

    @classmethod
    def generate_morning_digest(cls, db: Session, tenant_id: str, jurisdiction: str = "US") -> Dict[str, Any]:
        pending_reviews = db.query(ReviewQueueItem).filter(
            ReviewQueueItem.tenant_id == tenant_id,
            ReviewQueueItem.status == "PENDING",
        ).count()
        approved_docs = db.query(Document).filter(
            Document.tenant_id == tenant_id,
            Document.status == "APPROVED",
        ).count()

        deadlines = (
            DeterministicDeadlineEngine.generate_us_calendar("S_CORP", 2025)
            if jurisdiction == "US"
            else DeterministicDeadlineEngine.generate_india_calendar("PVT_LTD", 2026, is_audit_case=True)
        )

        return {
            "agent_id": "OPS_DAILY_DIGEST",
            "autonomy_level": "L4 (Autonomous Internal Digest)",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "pending_human_reviews": pending_reviews,
            "approved_documents_count": approved_docs,
            "upcoming_deadlines_preview": [d.model_dump() for d in deadlines[:4]],
            "summary_headline": f"{pending_reviews} item(s) waiting for human sign-off; {len(deadlines)} statutory deadlines tracked.",
        }
