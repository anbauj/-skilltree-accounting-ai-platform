import uuid
from datetime import datetime, date
from typing import List, Optional, Tuple
from pydantic import BaseModel, Field


class GLTransaction(BaseModel):
    id: str
    date: str
    reference: str
    account_code: str
    account_name: str
    amount: float
    type: str  # 'DEBIT' or 'CREDIT'


class BankFeedItem(BaseModel):
    id: str
    date: str
    description: str
    amount: float
    type: str  # 'DEBIT' or 'CREDIT'


class StagedJournalEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_id: str
    status: str = "STAGED_FOR_APPROVAL"  # 'STAGED_FOR_APPROVAL', 'APPROVED_POSTED', 'REJECTED'
    entry_date: str
    memo: str
    debit_account: str
    credit_account: str
    amount: float
    source_reconciliation_item: str
    staged_by_agent: str = "BOOKKEEPING_RECONCILIATION_AGENT"
    approved_by: Optional[str] = None
    posted_at: Optional[str] = None


class ReconciliationReport(BaseModel):
    client_id: str
    statement_period: str
    bank_closing_balance: float
    gl_closing_balance: float
    variance: float
    matched_count: int
    unmatched_bank_items: List[BankFeedItem]
    unmatched_gl_items: List[GLTransaction]
    staged_entries: List[StagedJournalEntry]
    is_fully_reconciled: bool


def _parse_iso_date(d_str: str) -> Optional[date]:
    try:
        return datetime.strptime(d_str[:10], "%Y-%m-%d").date()
    except Exception:
        return None


class BankReconciliationEngine:
    """
    Automates matching of bank feed transactions with ledger entries.
    Uses amount + direction + configurable date window (default ±5 days)
    sorted by closest date proximity to prevent cross-matching equal amounts.
    Generates staged journal entries without autonomous ledger posting.
    """

    @classmethod
    def reconcile(
        cls,
        client_id: str,
        period: str,
        bank_closing_balance: float,
        gl_closing_balance: float,
        bank_feed: List[BankFeedItem],
        gl_entries: List[GLTransaction],
        max_date_window_days: int = 5,
    ) -> ReconciliationReport:
        matched_bank_ids = set()
        matched_gl_ids = set()
        staged_entries: List[StagedJournalEntry] = []

        # Build candidate pairs (date_diff_days, bank_idx, gl_idx)
        candidates: List[Tuple[int, str, str]] = []
        for b_item in bank_feed:
            b_dt = _parse_iso_date(b_item.date)
            for gl_item in gl_entries:
                if abs(b_item.amount - gl_item.amount) >= 0.01 or b_item.type != gl_item.type:
                    continue
                g_dt = _parse_iso_date(gl_item.date)
                if b_dt and g_dt:
                    delta = abs((b_dt - g_dt).days)
                    if delta > max_date_window_days:
                        continue
                else:
                    delta = 0
                candidates.append((delta, b_item.id, gl_item.id))

        # Optimal greedy assignment by smallest date delta first
        candidates.sort(key=lambda c: c[0])
        for delta, b_id, g_id in candidates:
            if b_id not in matched_bank_ids and g_id not in matched_gl_ids:
                matched_bank_ids.add(b_id)
                matched_gl_ids.add(g_id)

        unmatched_bank = [b for b in bank_feed if b.id not in matched_bank_ids]
        unmatched_gl = [g for g in gl_entries if g.id not in matched_gl_ids]

        # Stage Journal Entries for unmatched bank items
        for ub in unmatched_bank:
            if "fee" in ub.description.lower() or "service charge" in ub.description.lower():
                staged_entries.append(StagedJournalEntry(
                    client_id=client_id,
                    entry_date=ub.date,
                    memo=f"Adjustment for bank service charge: {ub.description}",
                    debit_account="6120 Bank & Merchant Service Charges",
                    credit_account="1010 Operating Checking Account",
                    amount=ub.amount,
                    source_reconciliation_item=ub.id
                ))
            elif ub.type == "CREDIT":
                staged_entries.append(StagedJournalEntry(
                    client_id=client_id,
                    entry_date=ub.date,
                    memo=f"Adjustment for unrecorded bank deposit: {ub.description}",
                    debit_account="1010 Operating Checking Account",
                    credit_account="4010 Unapplied Customer Deposits",
                    amount=ub.amount,
                    source_reconciliation_item=ub.id
                ))

        variance = round(bank_closing_balance - gl_closing_balance, 2)
        is_reconciled = (len(unmatched_bank) == 0 and len(unmatched_gl) == 0 and abs(variance) < 0.01)

        return ReconciliationReport(
            client_id=client_id,
            statement_period=period,
            bank_closing_balance=bank_closing_balance,
            gl_closing_balance=gl_closing_balance,
            variance=variance,
            matched_count=len(matched_bank_ids),
            unmatched_bank_items=unmatched_bank,
            unmatched_gl_items=unmatched_gl,
            staged_entries=staged_entries,
            is_fully_reconciled=is_reconciled
        )
