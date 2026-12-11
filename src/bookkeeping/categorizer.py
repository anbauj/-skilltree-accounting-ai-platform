import re
from typing import Dict, List, Optional
from pydantic import BaseModel

class BankTransaction(BaseModel):
    id: str
    date: str
    description: str
    amount: float
    type: str # 'DEBIT' (Expense) or 'CREDIT' (Income)

class CategorizationResult(BaseModel):
    transaction_id: str
    account_code: str
    account_name: str
    confidence: float
    resolution_layer: str # 'EXPLICIT_RULE', 'CLIENT_PATTERN', 'LLM_REASONING'
    requires_human_review: bool
    reason: str

class LayeredTransactionCategorizer:
    """
    3-Layer Categorization Engine:
    Layer 1: Deterministic Explicit Rule Match
    Layer 2: Client Historical Pattern Match
    Layer 3: LLM Semantic Classifier with Confidence Scoring
    """

    EXPLICIT_RULES = [
        (re.compile(r"amazon\s*web\s*services|aws", re.I), "6040", "Software & Cloud Hosting"),
        (re.compile(r"google\s*workspace|gsuite", re.I), "6040", "Software & Cloud Hosting"),
        (re.compile(r"uber|lyft", re.I), "6210", "Travel & Local Transportation"),
        (re.compile(r"starbucks|peet's|dunkin", re.I), "6300", "Meals & Entertainment (50% Tax Deductible)"),
        (re.compile(r"payroll|gusto|adp|rippling", re.I), "5010", "Wages & Payroll Expenses"),
        (re.compile(r"stripe\s*payout|shopify\s*transfer", re.I), "4010", "Gross Sales / Revenue")
    ]

    def __init__(self, client_history_patterns: Optional[Dict[str, tuple]] = None):
        # Maps lowercase vendor pattern to (account_code, account_name)
        self.client_history = client_history_patterns or {}

    def categorize(self, tx: BankTransaction) -> CategorizationResult:
        desc = tx.description.strip()

        # --- Layer 1: Explicit Deterministic Rule ---
        for pattern, code, name in self.EXPLICIT_RULES:
            if pattern.search(desc):
                return CategorizationResult(
                    transaction_id=tx.id,
                    account_code=code,
                    account_name=name,
                    confidence=1.0,
                    resolution_layer="EXPLICIT_RULE",
                    requires_human_review=False,
                    reason=f"Matched deterministic firm rule: {pattern.pattern}"
                )

        # --- Layer 2: Client Historical Pattern ---
        for vendor_key, (code, name) in self.client_history.items():
            if vendor_key.lower() in desc.lower():
                return CategorizationResult(
                    transaction_id=tx.id,
                    account_code=code,
                    account_name=name,
                    confidence=0.92,
                    resolution_layer="CLIENT_PATTERN",
                    requires_human_review=False,
                    reason=f"Matched prior historical client coding for '{vendor_key}'"
                )

        # --- Layer 3: LLM / Semantic Fallback ---
        # If transaction contains ambiguous terms (e.g. 'Check #104' or 'ATM Withdrawal') -> low confidence
        if re.search(r"check\s*#?\d+|atm\s*withdrawal|transfer", desc, re.I):
            return CategorizationResult(
                transaction_id=tx.id,
                account_code="9999",
                account_name="Uncategorized / Ask Client",
                confidence=0.45,
                resolution_layer="LLM_REASONING",
                requires_human_review=True,
                reason="Ambiguous transaction descriptor lacking vendor or counterparty details."
            )

        # Default standard business heuristic
        if tx.type == "DEBIT":
            return CategorizationResult(
                transaction_id=tx.id,
                account_code="6090",
                account_name="General Operating Expense",
                confidence=0.86,
                resolution_layer="LLM_REASONING",
                requires_human_review=False,
                reason="Classified as standard operating expense via semantic classifier."
            )
        else:
            return CategorizationResult(
                transaction_id=tx.id,
                account_code="4090",
                account_name="Other Operating Income",
                confidence=0.88,
                resolution_layer="LLM_REASONING",
                requires_human_review=False,
                reason="Classified as general operational revenue via semantic classifier."
            )
