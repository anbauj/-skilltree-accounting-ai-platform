from typing import Optional, List
from pydantic import BaseModel, Field, model_validator

class BankTransactionLine(BaseModel):
    date: str
    description: str
    amount: float
    transaction_type: str # 'DEBIT' or 'CREDIT'

class BankStatementSchema(BaseModel):
    bank_name: Optional[str] = None
    account_number: str
    statement_start_date: str
    statement_end_date: str
    
    opening_balance: float
    total_deposits: float
    total_withdrawals: float
    closing_balance: float
    
    transactions: List[BankTransactionLine] = []
    validation_flags: List[str] = []

    @model_validator(mode="after")
    def validate_reconciliation_math(self) -> "BankStatementSchema":
        flags = []
        
        # 1. Statement Header Tie-out: Opening + Deposits - Withdrawals = Closing
        computed_closing = round(self.opening_balance + self.total_deposits - self.total_withdrawals, 2)
        if abs(computed_closing - self.closing_balance) > 0.05:
            flags.append(
                f"Reconciliation Mismatch: Opening ({self.opening_balance}) + Deposits ({self.total_deposits}) - Withdrawals ({self.total_withdrawals}) = {computed_closing}, but stated closing balance is {self.closing_balance}."
            )

        # 2. Line Items Tie-out if line items are parsed
        if self.transactions:
            sum_deposits = round(sum(t.amount for t in self.transactions if t.transaction_type == "CREDIT"), 2)
            sum_withdrawals = round(sum(t.amount for t in self.transactions if t.transaction_type == "DEBIT"), 2)

            if abs(sum_deposits - self.total_deposits) > 0.05:
                flags.append(f"Line item credits sum ({sum_deposits}) does not match header total deposits ({self.total_deposits}).")
            if abs(sum_withdrawals - self.total_withdrawals) > 0.05:
                flags.append(f"Line item debits sum ({sum_withdrawals}) does not match header total withdrawals ({self.total_withdrawals}).")

        self.validation_flags = flags
        return self
