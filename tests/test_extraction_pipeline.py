import pytest
from src.pipeline.redaction import LayoutAwarePIIRedactor
from src.pipeline.pipeline_runner import UnifiedExtractionPipeline

def test_pii_redaction_and_rehydration():
    sample_text = "Client SSN is 987-65-4321 and EIN is 12-3456789. Indian PAN is ABCDE1234F."
    mask_result = LayoutAwarePIIRedactor.redact(sample_text)
    
    assert "987-65-4321" not in mask_result.redacted_text
    assert "12-3456789" not in mask_result.redacted_text
    assert "ABCDE1234F" not in mask_result.redacted_text
    assert len(mask_result.token_vault) == 3

    # Rehydrate
    rehydrated = LayoutAwarePIIRedactor.rehydrate(mask_result.redacted_text, mask_result.token_vault)
    assert rehydrated == sample_text

def test_w2_deterministic_validation_pass_and_fail():
    raw_text = "Form W-2 EIN: 12-3456789 SSN: 123-45-6789"
    
    # 1. Valid W-2
    valid_data = {
        "employer_ein": "12-3456789",
        "employee_ssn": "123-45-6789",
        "box1_wages_tips_compensation": 100000.0,
        "box2_federal_income_tax_withheld": 18000.0,
        "box3_social_security_wages": 100000.0,
        "box4_social_security_tax_withheld": 6200.0, # Exactly 6.2%
        "box5_medicare_wages_tips": 100000.0,
        "box6_medicare_tax_withheld": 1450.0  # Exactly 1.45%
    }
    res_valid = UnifiedExtractionPipeline.process("W-2", raw_text, valid_data)
    assert res_valid.is_valid is True
    assert len(res_valid.validation_flags) == 0

    # 2. Invalid W-2 (Tax arithmetic mismatch)
    invalid_data = dict(valid_data)
    invalid_data["box4_social_security_tax_withheld"] = 4500.0 # Wrong SS tax!
    res_invalid = UnifiedExtractionPipeline.process("W-2", raw_text, invalid_data)
    assert res_invalid.is_valid is False
    assert any("does not tie out to 6.2%" in f for f in res_invalid.validation_flags)

def test_bank_statement_reconciliation():
    raw_text = "Acct 9876543210 Period Jan 1 to Jan 31"
    
    # Valid Bank Statement: 10000 + 5000 - 3000 = 12000
    valid_stmt = {
        "account_number": "9876543210",
        "statement_start_date": "2026-01-01",
        "statement_end_date": "2026-01-31",
        "opening_balance": 10000.0,
        "total_deposits": 5000.0,
        "total_withdrawals": 3000.0,
        "closing_balance": 12000.0,
        "transactions": [
            {"date": "2026-01-10", "description": "Client Wire", "amount": 5000.0, "transaction_type": "CREDIT"},
            {"date": "2026-01-15", "description": "Office Rent", "amount": 3000.0, "transaction_type": "DEBIT"}
        ]
    }
    res = UnifiedExtractionPipeline.process("BANK_STATEMENT", raw_text, valid_stmt)
    assert res.is_valid is True

    # Broken Statement
    broken_stmt = dict(valid_stmt)
    broken_stmt["closing_balance"] = 14500.0 # Math fails!
    res_broken = UnifiedExtractionPipeline.process("BANK_STATEMENT", raw_text, broken_stmt)
    assert res_broken.is_valid is False
    assert any("Reconciliation Mismatch" in f for f in res_broken.validation_flags)

def test_gst_invoice_intra_vs_inter_state():
    raw_text = "Tax Invoice GSTIN 27AABCT1234A1Z5 to 27BBBBT5678B1Z2"
    
    # Intra-state: Both state code 27 (Maharashtra)
    intra_invoice = {
        "supplier_gstin": "27AABCT1234A1Z5",
        "buyer_gstin": "27BBBBT5678B1Z2",
        "invoice_number": "INV-2026-001",
        "invoice_date": "2026-02-15",
        "taxable_value": 10000.0,
        "cgst_amount": 900.0,
        "sgst_amount": 900.0,
        "igst_amount": 0.0,
        "total_invoice_value": 11800.0
    }
    res_intra = UnifiedExtractionPipeline.process("GST_INVOICE", raw_text, intra_invoice)
    assert res_intra.is_valid is True

    # Error case: Inter-state (27 to 06) incorrectly charging CGST/SGST instead of IGST
    inter_error = dict(intra_invoice)
    inter_error["buyer_gstin"] = "06BBBBT5678B1Z2" # Haryana (06)
    res_inter = UnifiedExtractionPipeline.process("GST_INVOICE", raw_text, inter_error)
    assert res_inter.is_valid is False
    assert any("Inter-state supply error" in f for f in res_inter.validation_flags)
