import re
from typing import Optional, List
from pydantic import BaseModel, model_validator

GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ALLOWED_GST_SLABS_PCT = {0.0, 0.25, 3.0, 5.0, 12.0, 18.0, 28.0}
VALID_INDIAN_STATE_CODES = {f"{i:02d}" for i in range(1, 39)} | {"97", "99"}


class GSTInvoiceSchema(BaseModel):
    supplier_gstin: str
    supplier_name: Optional[str] = None
    buyer_gstin: str
    buyer_name: Optional[str] = None
    invoice_number: str
    invoice_date: str

    taxable_value: float
    cgst_amount: float = 0.0
    sgst_amount: float = 0.0
    igst_amount: float = 0.0
    total_invoice_value: float
    enforce_checksum: bool = False

    validation_flags: List[str] = []
    checksum_warnings: List[str] = []

    @staticmethod
    def compute_modulo36_check_digit(gstin_first_14: str) -> str:
        """
        Official GSTN Modulo-36 check-digit calculation over the first 14 characters of a GSTIN.
        """
        factor = 1
        total = 0
        for ch in gstin_first_14.upper():
            code_point = GSTIN_CHARS.index(ch)
            digit = factor * code_point
            digit = (digit // 36) + (digit % 36)
            total += digit
            factor = 2 if factor == 1 else 1
        remainder = total % 36
        check_code_point = (36 - remainder) % 36
        return GSTIN_CHARS[check_code_point]

    @classmethod
    def verify_modulo36_checksum(cls, gstin: str) -> bool:
        clean = gstin.strip().upper()
        if not re.match(r"^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", clean):
            return False
        expected = cls.compute_modulo36_check_digit(clean[:14])
        return clean[14] == expected

    @model_validator(mode="after")
    def validate_gst_rules(self) -> "GSTInvoiceSchema":
        flags = []
        chk_warnings = []

        # 0. Format & State Code Check
        for label, g in [("Supplier GSTIN", self.supplier_gstin), ("Buyer GSTIN", self.buyer_gstin)]:
            if not (g.startswith("[") and g.endswith("]")):
                if len(g) != 15 or g[:2] not in VALID_INDIAN_STATE_CODES:
                    flags.append(f"{label} ({g}) has an invalid 15-character structure or unrecognized state code.")
                elif not self.verify_modulo36_checksum(g):
                    msg = f"{label} ({g}) failed Modulo-36 check-digit verification (expected '{self.compute_modulo36_check_digit(g[:14])}')."
                    chk_warnings.append(msg)
                    if self.enforce_checksum:
                        flags.append(msg)

        # 1. Math Tie-Out
        total_tax = round(self.cgst_amount + self.sgst_amount + self.igst_amount, 2)
        computed_total = round(self.taxable_value + total_tax, 2)
        if abs(computed_total - self.total_invoice_value) > 0.05:
            flags.append(
                f"GST Invoice Math Error: Taxable ({self.taxable_value}) + CGST ({self.cgst_amount}) + SGST ({self.sgst_amount}) + IGST ({self.igst_amount}) = {computed_total}, but stated total is {self.total_invoice_value}."
            )

        # 2. Allowed GST Rate Slab Check (0%, 0.25%, 3%, 5%, 12%, 18%, 28%)
        if self.taxable_value > 0:
            effective_rate_pct = round((total_tax / self.taxable_value) * 100, 2)
            if not any(abs(effective_rate_pct - slab) <= 0.15 for slab in ALLOWED_GST_SLABS_PCT):
                flags.append(
                    f"Non-standard GST slab rate ({effective_rate_pct}%). Allowed slabs: {sorted(ALLOWED_GST_SLABS_PCT)}%."
                )

        # 3. Place of Supply / Intra vs Inter-State Rule
        if len(self.supplier_gstin) >= 2 and len(self.buyer_gstin) >= 2:
            supplier_state = self.supplier_gstin[:2]
            buyer_state = self.buyer_gstin[:2]

            if supplier_state == buyer_state:
                if abs(self.cgst_amount - self.sgst_amount) > 0.02:
                    flags.append(f"Intra-state supply error: CGST ({self.cgst_amount}) must equal SGST ({self.sgst_amount}).")
                if self.igst_amount > 0:
                    flags.append(
                        f"Intra-state supply error: IGST ({self.igst_amount}) cannot be charged when supplier and buyer are in the same state ({supplier_state})."
                    )
            else:
                if self.cgst_amount > 0 or self.sgst_amount > 0:
                    flags.append(
                        f"Inter-state supply error: CGST/SGST cannot be charged for inter-state supply ({supplier_state} to {buyer_state}). IGST should apply."
                    )

        self.validation_flags = flags
        self.checksum_warnings = chk_warnings
        return self
