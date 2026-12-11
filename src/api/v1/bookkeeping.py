from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List
from src.core.database import get_db
from src.core.auth import get_auth_context, AuthContext
from src.core.security import log_audit_event
from src.bookkeeping.categorizer import LayeredTransactionCategorizer, BankTransaction, CategorizationResult
from src.bookkeeping.reconciliation import BankReconciliationEngine, BankFeedItem, GLTransaction, ReconciliationReport

router = APIRouter(prefix="/bookkeeping", tags=["Bookkeeping & Reconciliation"])

categorizer = LayeredTransactionCategorizer()


class BatchCategorizeRequest(BaseModel):
    transactions: List[BankTransaction]


class ReconciliationRequest(BaseModel):
    client_id: str
    period: str
    bank_closing_balance: float
    gl_closing_balance: float
    bank_feed: List[BankFeedItem]
    gl_entries: List[GLTransaction]


@router.post("/categorize", response_model=List[CategorizationResult])
def batch_categorize(
    payload: BatchCategorizeRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    results = [categorizer.categorize(tx) for tx in payload.transactions]
    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=ctx.user_id,
        action="BOOKKEEPING_BATCH_CATEGORIZED",
        resource_type="BOOKKEEPING",
        resource_id="BATCH_CATEGORIZER",
        payload={
            "total_transactions": len(results),
            "flagged_for_review": sum(1 for r in results if r.requires_human_review),
        },
    )
    return results


@router.post("/reconcile", response_model=ReconciliationReport)
def run_reconciliation(
    payload: ReconciliationRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """
    Automated reconciliation matching. Prepares STAGED journal entries
    for human review without directly posting to external ledgers.
    """
    report = BankReconciliationEngine.reconcile(
        client_id=payload.client_id,
        period=payload.period,
        bank_closing_balance=payload.bank_closing_balance,
        gl_closing_balance=payload.gl_closing_balance,
        bank_feed=payload.bank_feed,
        gl_entries=payload.gl_entries,
    )
    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=ctx.user_id,
        action="BANK_RECONCILIATION_STAGED",
        resource_type="CLIENT",
        resource_id=payload.client_id,
        payload={
            "period": payload.period,
            "matched_count": report.matched_count,
            "staged_entries": len(report.staged_entries),
            "variance": report.variance,
        },
    )
    return report
