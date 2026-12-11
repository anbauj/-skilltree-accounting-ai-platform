from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional, List
from sqlalchemy.orm import Session
from src.core.database import get_db
from src.core.auth import get_auth_context, AuthContext
from src.models.knowledge import KnowledgeSourceModel
from src.knowledge.retrieval import AuthoritativeRetrievalEngine, KnowledgeDocument, ResearchAnswer

router = APIRouter(prefix="/knowledge", tags=["Authoritative Knowledge & Research"])

INITIAL_STATUTORY_AND_SOP_SEED = [
    KnowledgeDocument(
        id="US-IRC-179",
        title="IRC §179 Election to expense certain depreciable business assets",
        content="Under Internal Revenue Code Section 179, a taxpayer may elect to treat the cost of any section 179 property as an expense which is not chargeable to capital account. The maximum deduction limitation for tax year 2025 is subject to phaseout threshold when property placed in service exceeds statutory limits.",
        jurisdiction="US",
        authority_rank=1,
        authority_label="STATUTE",
        citation_reference="IRC §179(a)-(b)",
        effective_date="2025-01-01",
    ),
    KnowledgeDocument(
        id="US-IRC-7216",
        title="IRC §7216 Disclosure or use of information by preparers of returns",
        content="Any person engaged in the business of preparing tax returns who knowingly or recklessly discloses or uses any return information for any purpose other than preparing a return shall be guilty of a misdemeanor. Disclosure to cloud or AI processing services requires prior signed written consent under Treas. Reg. §301.7216-3.",
        jurisdiction="US",
        authority_rank=1,
        authority_label="STATUTE",
        citation_reference="IRC §7216(a); Treas. Reg. §301.7216-3",
        effective_date="2024-01-01",
    ),
    KnowledgeDocument(
        id="US-REG-CIR230",
        title="Treasury Department Circular 230 §10.35 Competence & Supervision Duties",
        content="A practitioner must possess the necessary competence to engage in practice before the Internal Revenue Service and must exercise supervisory responsibility over automated tools, junior preparers, and workpapers. No AI agent may sign a return or render final tax conclusions.",
        jurisdiction="US",
        authority_rank=2,
        authority_label="REGULATION",
        citation_reference="31 CFR Part 10 (Circular 230) §10.35",
        effective_date="2024-01-01",
    ),
    KnowledgeDocument(
        id="US-REG-FTC-SAFEGUARDS",
        title="FTC Safeguards Rule 16 CFR Part 314 Written Information Security Plan (WISP)",
        content="Tax preparation firms and accounting practices are financial institutions required to maintain a Written Information Security Plan (WISP), encrypt customer information at rest and in transit, enforce multi-factor authentication and role-based access controls, and maintain audit logs.",
        jurisdiction="US",
        authority_rank=2,
        authority_label="REGULATION",
        citation_reference="16 CFR §314.4(c)",
        effective_date="2024-06-09",
    ),
    KnowledgeDocument(
        id="US-GUID-SCORP-COMP",
        title="IRS Revenue Ruling 74-44 & Reasonable Compensation for S-Corporation Officers",
        content="Corporate officers who provide more than minor services to an S-Corporation and receive or are entitled to receive distributions must be paid reasonable W-2 wages subject to FICA (OASDI and Medicare) taxes before non-wage shareholder distributions are taken.",
        jurisdiction="US",
        authority_rank=3,
        authority_label="OFFICIAL_GUIDANCE",
        citation_reference="Rev. Rul. 74-44; IRC §3121(d)(1)",
        effective_date="2025-01-01",
    ),
    KnowledgeDocument(
        id="US-GUID-OASDI-2025",
        title="SSA & IRS 2025 OASDI Social Security Wage Base Cap ($176,100) & Additional Medicare Tax",
        content="For tax year 2025, the maximum earnings subject to the 6.2% Social Security (OASDI) tax is $176,100 (maximum withholding $10,918.20). An employer must also withhold a 0.9% Additional Medicare Tax on an employee's wages and compensation exceeding $200,000 in a calendar year.",
        jurisdiction="US",
        authority_rank=3,
        authority_label="OFFICIAL_GUIDANCE",
        citation_reference="IRC §3101(a)-(b)(2); SSA 2025 COLA Notice",
        effective_date="2025-01-01",
    ),
    KnowledgeDocument(
        id="US-FIRM-SOP-CLOSE",
        title="Firm SOP: Month-End Bank Reconciliation & Staged Journal Entries",
        content="Firm Standard Operating Procedure SOP-BK-04: All bank feed exceptions over $25 must be matched within a ±5 day window or staged as draft adjustment entries. No AI agent may post directly to QuickBooks Online or Xero without bookkeeper approval.",
        jurisdiction="US",
        authority_rank=4,
        authority_label="FIRM_SOP",
        citation_reference="Firm SOP-BK-04 v2.3 ¶2",
        effective_date="2025-01-01",
    ),
    KnowledgeDocument(
        id="IN-IT-44AB",
        title="Section 44AB of Income-tax Act 1961: Audit of accounts of certain persons",
        content="Every person carrying on business shall get his accounts of such previous year audited by a Chartered Accountant before the specified date (30th September) if his total sales, turnover or gross receipts exceed one crore rupees (or ten crore rupees if cash receipts and payments do not exceed 5%).",
        jurisdiction="IN",
        authority_rank=1,
        authority_label="STATUTE",
        citation_reference="Income-tax Act, 1961 Section 44AB",
        effective_date="2024-04-01",
    ),
    KnowledgeDocument(
        id="IN-CGST-16",
        title="Section 16 of CGST Act 2017: Eligibility and conditions for taking input tax credit",
        content="A registered person shall be entitled to take credit of input tax charged on any supply of goods or services if in possession of a tax invoice, detail is reflected in GSTR-2B, goods/services have been received, tax has been paid to the Government, and return under Section 39 has been furnished.",
        jurisdiction="IN",
        authority_rank=1,
        authority_label="STATUTE",
        citation_reference="CGST Act, 2017 Section 16(2)",
        effective_date="2023-10-01",
    ),
    KnowledgeDocument(
        id="IN-DPDP-2023",
        title="Digital Personal Data Protection Act 2023 Section 6 & 8: Verifiable Consent & Data Fiduciary Duties",
        content="A Data Fiduciary shall process personal and financial records only for a lawful purpose for which the Data Principal has given free, specific, informed, unconditional, and unambiguous consent with a clear affirmative action, and must implement reasonable security safeguards to prevent personal data breach.",
        jurisdiction="IN",
        authority_rank=1,
        authority_label="STATUTE",
        citation_reference="DPDP Act, 2023 Sections 6 & 8(5)",
        effective_date="2023-08-11",
    ),
    KnowledgeDocument(
        id="IN-IT-194J",
        title="Section 194J & 194C of Income-tax Act 1961: TDS on Professional, Technical & Contractor Payments",
        content="Any person, not being an individual or HUF exempt from audit, responsible for paying any sum by way of fees for professional services (10% TDS) or technical services (2% TDS) exceeding Rs. 30,000 in a financial year shall deduct income-tax at source at the time of credit or payment, whichever is earlier.",
        jurisdiction="IN",
        authority_rank=1,
        authority_label="STATUTE",
        citation_reference="Income-tax Act, 1961 Sections 194J & 194C",
        effective_date="2024-04-01",
    ),
    KnowledgeDocument(
        id="IN-FIRM-SOP-GST",
        title="Firm SOP: GSTR-2B vs Purchase Register Reconciliation & Modulo-36 Verification",
        content="Firm Standard Operating Procedure SOP-IN-02: Every supplier tax invoice must pass deterministic 15-character GSTIN Modulo-36 checksum validation and slab rate verification (5%, 12%, 18%, 28%) prior to staging Input Tax Credit (ITC) claims in GSTR-3B.",
        jurisdiction="IN",
        authority_rank=4,
        authority_label="FIRM_SOP",
        citation_reference="Firm SOP-IN-02 v3.1 ¶4",
        effective_date="2025-04-01",
    ),
]


def ensure_knowledge_seeded(db: Session) -> List[KnowledgeDocument]:
    existing_ids = {r.id for r in db.query(KnowledgeSourceModel).all()}
    added = False
    for doc in INITIAL_STATUTORY_AND_SOP_SEED:
        if doc.id not in existing_ids:
            db.add(
                KnowledgeSourceModel(
                    id=doc.id,
                    tenant_id=doc.tenant_id,
                    title=doc.title,
                    content=doc.content,
                    jurisdiction=doc.jurisdiction,
                    authority_rank=doc.authority_rank,
                    authority_label=doc.authority_label,
                    citation_reference=doc.citation_reference,
                    effective_date=doc.effective_date,
                    is_client_confidential=doc.is_client_confidential,
                    client_id=doc.client_id,
                )
            )
            added = True
    if added:
        db.commit()

    rows = db.query(KnowledgeSourceModel).all()
    return [
        KnowledgeDocument(
            id=r.id,
            tenant_id=r.tenant_id,
            title=r.title,
            content=r.content,
            jurisdiction=r.jurisdiction,
            authority_rank=r.authority_rank,
            authority_label=r.authority_label,
            citation_reference=r.citation_reference,
            effective_date=r.effective_date,
            is_client_confidential=r.is_client_confidential,
            client_id=r.client_id,
        )
        for r in rows
    ]


class ResearchQuery(BaseModel):
    query: str
    jurisdiction: str = "US"
    as_of_date: Optional[str] = None
    client_id: Optional[str] = None


@router.get("/corpus")
def list_knowledge_corpus(
    jurisdiction: Optional[str] = None,
    db: Session = Depends(get_db),
):
    corpus = ensure_knowledge_seeded(db)
    if jurisdiction:
        corpus = [d for d in corpus if d.jurisdiction == jurisdiction.upper()]
    return corpus


@router.post("/research", response_model=ResearchAnswer)
def conduct_research(
    payload: ResearchQuery,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    corpus = ensure_knowledge_seeded(db)
    engine = AuthoritativeRetrievalEngine(corpus)
    return engine.search(
        query=payload.query,
        jurisdiction=payload.jurisdiction,
        as_of_date=payload.as_of_date,
        tenant_id=ctx.tenant_id,
        client_id=payload.client_id,
    )
