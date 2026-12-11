# Project Review: Accounting AI Platform

Scope: architecture, backend code, security and compliance, UI/UX, missing features, and the proposed one-page redesign. **I have not changed any code.**

---

## 0. The honest summary

What exists is a **well-structured skeleton with tests**. It is not yet a working system. Most of the "intelligence" is mocked, the UI is static HTML with hardcoded numbers, and several security claims in the docs are not true in the code yet. The structure (policy engine, registry, review queue, deterministic engines, audit log) is the right shape and can be built on. The gaps below are what stand between it and a real pilot.

---

## 1. Architecture

| # | Finding | Severity | Suggestion |
|---|---|---|---|
| 1.1 | The workflow engine runs **synchronously inside the HTTP request**. It has no retries, no timeouts and no durable resume after a crash. It is called "Temporal-style" but it is a plain function. | High | Move it to a real queue or workflow runner (Temporal, or a lighter option such as Celery/RQ/Arq first). The API should return `202 Accepted` plus a workflow id. |
| 1.2 | Re-running `/process` on the same document creates **duplicate extraction rows** and a second review item. | High | Make workflows idempotent: one active workflow per document, and upsert extractions. |
| 1.3 | Two redaction implementations exist (`core/security.py` and `pipeline/redaction.py`), and the workflow uses the weaker one. | Medium | Keep one redactor, `pipeline/redaction.py`, and wire it into the workflow. |
| 1.4 | The pipeline schemas (W-2, 1099, bank, GST) are **not connected** to the workflow. The workflow has its own hardcoded W-2 logic. | High | The workflow should call `UnifiedExtractionPipeline` and choose the schema from the classifier output. |
| 1.5 | There is **no classification step**. `doc_type = "W-2"` is hardcoded. | High | Add a classifier activity that returns a confidence score. Low-confidence results go to the queue (spec §5.1). |
| 1.6 | The policy engine exists but the **workflow doesn't use it**. The workflow calls the consent check directly. | High | Every agent action should go through `PolicyEngine.evaluate()`. That is the whole point of having one. |
| 1.7 | The LLM gateway isn't used anywhere in the pipeline, and its cost is estimated from **word count**, not tokens. | Medium | Route all model calls through the gateway and use real token counts from the provider response. |
| 1.8 | Model names and prices are hardcoded in `llm_gateway.py`. That contradicts the spec ("no hardcoded model names"). | Low | Move them into registry or config data. |
| 1.9 | The vendor `AZURE_OPENAI_US` is hardcoded in the consent check. | Medium | Read the vendor from the agent registry entry. |
| 1.10 | Jurisdiction "packs" are just `if US / elif IN` branches in code. | Medium | Make packs pluggable modules (`packs/us/`, `packs/in/`) with deadlines, schemas, PII patterns and consent templates, loaded from the tenant's jurisdiction. |
| 1.11 | The knowledge engine keeps its corpus **in memory, seeded in the API file**. | Medium | Store sources in the DB with version and effective date. Add hybrid search (pgvector plus keyword), as the spec says. |
| 1.12 | There are no DB migrations. `create_all` is used. | Medium | Add Alembic before the schema changes again. |

## 2. Security and compliance (the most important section)

| # | Finding | Severity | Suggestion |
|---|---|---|---|
| 2.1 | **No authentication.** Tenant identity comes from a client-supplied `X-Tenant-ID` header, so anyone can read any tenant's data by changing it. | Critical | Use SSO/OIDC (Auth0, Entra, Clerk) and take the tenant and user from the verified token, never from a header. |
| 2.2 | **No RBAC.** Any caller can approve reviews, kill agents or record consent. `reviewer_id` is free text in the request body. | Critical | Role checks per endpoint, with the reviewer identity taken from the session. Only a Partner may promote autonomy. |
| 2.3 | `raw_unredacted_value` stores SSNs and EINs **in plaintext** in the DB, and the review API returns them to anyone. | Critical | Use a vault or encrypted column with field-level permissions. Mask by default and log every "reveal". |
| 2.4 | The token vault (SSN/EIN mapping) is saved in plaintext in `workflow.state_data`. | Critical | Same fix as 2.3. Never persist raw PII next to its tokens. |
| 2.5 | The audit log is called "immutable" but it is an ordinary table that can be updated or deleted. | High | Use a hash chain (each row stores the hash of the previous row) plus DB permissions that allow insert only. Optionally export to WORM storage. |
| 2.6 | There is **no row-level security**. SQLite cannot do it. | High | Move to Postgres with RLS policies on `tenant_id`, as the spec requires. |
| 2.7 | Weaknesses in the PII regexes: `BANK_ACCOUNT` (`\d{8,17}`) also matches amounts, dates and phone numbers. SSNs written without dashes are missed. Overlapping matches (GSTIN contains a PAN) produce garbled replacements. | High | Use a proper detector (for example Microsoft Presidio) with context words, and resolve overlapping matches. |
| 2.8 | Model extraction maps tokens by **list position** (`token_vault.keys()[1]`), so an SSN can be labelled as the EIN. | High | Map by token type and position span. |
| 2.9 | **No prompt-injection defence** is implemented, although the spec calls it out. | High | Add delimiting, stripping of active content, tool allow-lists per agent, and an adversarial test set. |
| 2.10 | CORS is `*` with credentials. | Medium | Restrict it to the app's own origin. |
| 2.11 | Datetimes are mixed: some timezone-aware, while SQLite stores naive values. Consent-expiry comparisons may be off by the UTC offset. | Medium | Use naive UTC everywhere, or Postgres `timestamptz`. |
| 2.12 | The UI claims "Valid IRS EIN checksum". **EINs have no checksum.** | Medium | Remove the claim. Validate the prefix against the IRS campus prefix list instead. False assurance is a professional-liability risk. |
| 2.13 | No documents are actually stored or encrypted. `storage_path` is only a string. | Medium | Use encrypted S3-compatible storage, signed URLs and retention rules. |
| 2.14 | There is no WISP or Safeguards Rule evidence collection, and no §7216 consent template text. | Medium | Add consent templates per pack and a page that exports security evidence. |

## 3. Correctness of the deterministic engines

| # | Finding | Suggestion |
|---|---|---|
| 3.1 | Deadline engine: **weekends only, no federal or state holidays** (for example DC Emancipation Day can move the April filing date). | Add holiday calendars per jurisdiction, and per state for US. |
| 3.2 | Calendar-year entities only. Fiscal year-ends are ignored (spec: "from entity type, **year-end**"). | Calculate "15th day of the Nth month after year-end". |
| 3.3 | No state returns, payroll (941/940, W-2/1099 issuance on Jan 31), FBAR or 1099 filings. | Add these to the US pack. |
| 3.4 | India: GST is **one hardcoded month** (August). No TDS returns (24Q/26Q), no MCA (AOC-4, MGT-7), no QRMP scheme, no GSTR-9. | Generate all 12 months and add TDS and ROC deadlines. |
| 3.5 | India ITR due dates are not modelled for transfer-pricing cases (Nov 30). | Add them. |
| 3.6 | The W-2 SS-tax check ignores the **wage base cap** (Box 3 cannot exceed about $176,100 for 2025). | Add the annual wage-base table to the pack. |
| 3.7 | Medicare check ignores the **0.9% Additional Medicare Tax** above $200k, so it will false-flag high earners. | Make the rule aware of the threshold. |
| 3.8 | GST check doesn't validate the GSTIN checksum (the last character *is* a checksum) or allowed rates (5/12/18/28%). | Add both. |
| 3.9 | Reconciliation matches on amount only. Two equal amounts can be cross-matched, and there is no date window or one-to-many matching. | Match on amount plus a date window, with greedy-then-optimal matching. |
| 3.10 | Penalty text strings (for example "5%/month") are informal and partly simplified. | Have the pack store citations only, reviewed by a professional. |

## 4. Testing and quality

- 10 tests, all on the happy path with mocks. **There are no API-level tests** (FastAPI `TestClient`), no tenant-isolation tests, no auth tests and no adversarial documents.
- Suggested additions: a cross-tenant leakage test, a PII-never-reaches-LLM test (assert the gateway prompt contains no raw SSN), duplicate-processing tests, and holiday/fiscal-year deadline tables.
- The evaluation harness only works for the categorizer. Make it generic: agent plus dataset plus scorer.
- No CI pipeline, linting (ruff), type checking (mypy) or coverage reporting.
- Tests need `PYTHONPATH` set manually. Add `pyproject.toml` and `conftest.py`.

## 5. UI/UX

| # | Finding | Suggestion |
|---|---|---|
| 5.1 | **Both pages are static mockups.** Nothing calls the API, and every number is hardcoded. | Wire them to the API. This is the biggest UX gap. |
| 5.2 | Bounding boxes are hand-placed pixels over an HTML imitation of a W-2. | Render the real PDF (PDF.js) and draw boxes from the normalized coordinates stored in the DB. |
| 5.3 | The "Approve Extractions (Promote to L2)" label is **wrong**. Approving a document is not promoting the agent. | Rename it to "Approve & File". Autonomy promotion is a separate Partner action. |
| 5.4 | "Kill switch" uses `alert()` and doesn't call the API. Overrides use `prompt()`. | Use proper confirmation modals with a reason field, as audit requires. |
| 5.5 | No keyboard flow in the review queue. Reviewers process hundreds of items. | Shortcuts: `J/K` next/previous field, `A` approve, `E` edit, `R` reject, `Tab` to the next flagged field. |
| 5.6 | Low-confidence and flagged fields don't stand out. All cards look the same. | Sort flagged fields first, use colour by confidence, and show the reason inline. |
| 5.7 | No login, no "my queue", no filters by client, deadline or assignee. | Add these. |
| 5.8 | No mobile layout. Your reference image is a mobile screenshot, and partners will approve from their phones. | Use a responsive design. |
| 5.9 | Visual style is a generic dark admin template, with no hierarchy or story. | See section 7. |

## 6. Missing from the spec's own P1 list

The spec's Phase 1 list includes several items that are **not built at all**:

1. **Missing-document chaser** (Documents, P1)
2. **Filing & naming agent** (Documents, P1)
3. **Reminder & escalation** (Deadlines, P1, the only L4 agent)
4. **Firm knowledge assistant over SOPs** (only a statutory keyword search exists)
5. **Workflow status & daily digest** (Practice ops, P1)
6. **Onboarding: lead intake, engagement letter, setup agent** (P1)
7. **Inbox triage** (Client comms, P1)
8. **AI-use policy monitor** (Risk, P1). This is important for the compliance story.
9. Notifications service (email, Slack/Teams)
10. Integrations: none yet. QBO, Xero, TaxDome and Karbon are mentioned but there is no connector or tool gateway.
11. Real OCR and document AI, plus a real LLM provider behind the mock flag
12. Shadow-mode runner (compare agent output against the human result over time)
13. Cost and spend dashboard per agent and per client
14. Deployment: no Dockerfile, no hosting, no backups, no `.env` handling

**Suggested order:** 2.1–2.4 (auth and PII) → 1.4–1.6 (wire the pieces together) → real OCR + LLM behind the gateway → API-connected UI → the P1 agents above → Postgres, RLS and deployment.

---

## 7. The one-page design (your reference image)

**Yes, this is very doable, and it suits the product better than tabs.** The reference tells the platform's story in one screen: *the firm's systems feed in → agents work in departments → humans approve → results come out.* That is exactly the architecture.

### How the reference maps onto our system

| Reference element | Our equivalent | Data source |
|---|---|---|
| Top strip "Clients and books" (inbox, bank feeds, QuickBooks…) | Integration layer, showing connection status | `/integrations` (new) |
| **Central radial hub** with numbered nodes | 12 departments from the agent catalog, sized by activity, with a pulse when an agent runs | Agent registry plus recent runs |
| Side cards (Onboarding 11 agents, Documents 13…) | Department cards listing each agent with its autonomy badge (L0–L4) and a kill toggle | `/agents` |
| "Yesterday" metrics (receipts chased, invoices sent, deadlines met 100%) | Success metrics from spec §11 | Audit log aggregates |
| **"Waits for you"** (approve from phone, tax returns, unsure items) | **Human review queue**, the heart of the product | `/reviews` |
| Agent log ("bank-feed-coder coded 114 transactions — done") | Live feed of the audit log | `/audit` (SSE/websocket) |
| "Documented workflows" (onboarding/letter-sender.md…) | Agent specification cards (spec §13 template) | Registry |
| Bottom "Connected" icon bar | Integration health | `/integrations` |

### Suggested layout (desktop)

```text
┌──────────────────────────────────────────────────────────────┐
│ Brand · tenant · jurisdiction pack · search · user           │
│ [Inbox][Bank feeds][QBO][Xero][Drive][Filing dates][Pay]     │ ← sources
├──────────┬───────────────────────────────────────┬───────────┤
│ Practice │                                       │ Documents │
│ Ops      │          RADIAL AGENT HUB             │ Deadlines │
│ Billing  │   (12 department nodes, live pulses,  │ Knowledge │
│ Tax      │    click = open department drawer)    │ Comms     │
│ Onboard  │                                       │ Risk/QC   │
├──────────┴───────────┬───────────────────────────┴───────────┤
│ Yesterday (metrics)  │  WAITS FOR YOU (review queue, top 5)  │
├──────────────────────┼───────────────────────────────────────┤
│ Agent log (live)     │  Upcoming deadlines (next 14 days)    │
├──────────────────────┴───────────────────────────────────────┤
│ Connected systems · health                                   │
└──────────────────────────────────────────────────────────────┘
```

Clicking any node, card or queue item opens a **side drawer**, so the user stays on one page. The two-pane review workspace opens as a full-screen overlay.

### Design direction
- Near-black background with a subtle grid, as in the reference. One accent colour per department, reused on the hub node, card and log entries, so the eye links them.
- A display font for headings (e.g. *Inter Tight* / *Space Grotesk*) and a monospace font for agent names and the log, as the reference does.
- Motion with a purpose: the hub node pulses when its agent runs, and a line animates toward "Waits for you" when something needs a human. That shows *agents prepare, people decide* visually.
- Mobile: the hub collapses into a horizontal department scroller and "Waits for you" moves to the top, because that is what a partner opens on a phone.

### Caveats
- The reference is a marketing poster. Used as a **work tool**, the hub must stay navigation, not decoration. The review queue and deadlines carry the real value and must stay readable.
- It needs live data to feel real. I'd build it **after** at least 5.1 (API wiring). Otherwise it is a prettier mockup.
- Tech: one HTML page with SVG for the hub (no build step), or React plus D3 if you want it to grow. Both can be served by the existing FastAPI server.

---

## Decisions for you

1. Should the redesign come **before** or **after** fixing auth/PII and wiring the UI to the API? I recommend after, or at least in parallel.
2. Should the hub show the **12 spec departments**, or only those with built agents (about 5 today)? Showing all 12 with "coming soon" nodes looks impressive but overstates what exists.
3. Single HTML file, or React?
