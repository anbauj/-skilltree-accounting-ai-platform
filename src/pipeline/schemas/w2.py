import re
from typing import Optional, List, Dict
from pydantic import BaseModel, Field, model_validator

# Valid IRS EIN Campus Prefixes (IRS Pub 1635)
VALID_IRS_EIN_PREFIXES = {
    "01", "02", "03", "04", "05", "06",
    "10", "11", "12", "13", "14", "15", "16",
    "20", "21", "22", "23", "24", "25", "26", "27",
    "30", "31", "32", "33", "34", "35", "36", "37", "38", "39",
    "40", "41", "42", "43", "44", "45", "46", "47", "48",
    "50", "51", "52", "53", "54", "55", "56", "57", "58", "59",
    "60", "61", "62", "63", "64", "65", "66", "67", "68",
    "71", "72", "73", "74", "75", "76", "77",
    "80", "81", "82", "83", "84", "85", "86", "87", "88",
    "90", "91", "92", "93", "94", "95", "98", "99",
}

# Annual Social Security OASDI Wage Base Caps
OASDI_WAGE_BASE_CAPS = {
    2023: 160200.0,
    2024: 168600.0,
    2025: 176100.0,
    2026: 181800.0,
}

ADDITIONAL_MEDICARE_THRESHOLD = 200000.0  # IRC §3101(b)(2) mandatory withholding threshold


class ExtractedField(BaseModel):
    value: str
    confidence: float = 1.0
    bounding_box: Optional[Dict[str, float]] = None


class FormW2Schema(BaseModel):
    tax_year: int = Field(default=2025)
    employer_ein: str
    employer_name: Optional[str] = None
    employee_ssn: str
    employee_name: Optional[str] = None

    # Financial fields
    box1_wages_tips_compensation: float
    box2_federal_income_tax_withheld: float
    box3_social_security_wages: float
    box4_social_security_tax_withheld: float
    box5_medicare_wages_tips: float
    box6_medicare_tax_withheld: float

    # Validation results populated by deterministic checks
    validation_flags: List[str] = []

    @staticmethod
    def validate_irs_ein_prefix(ein: str) -> bool:
        """
        Validates that a raw EIN (XX-XXXXXXX) begins with an active IRS campus prefix.
        Note: IRS EINs do not have a check digit; validation uses campus prefix rules.
        """
        if ein.startswith("[") and ein.endswith("]"):
            return True  # Tokenized placeholder
        m = re.match(r"^(\d{2})-\d{7}$", ein.strip())
        if not m:
            return False
        return m.group(1) in VALID_IRS_EIN_PREFIXES

    @model_validator(mode="after")
    def validate_w2_arithmetic(self) -> "FormW2Schema":
        flags = []

        # 0. IRS EIN Campus Prefix validation
        if not self.validate_irs_ein_prefix(self.employer_ein):
            flags.append(f"Employer EIN ({self.employer_ein}) has an invalid format or unrecognized IRS campus prefix.")

        # 1. Social Security Tax Tie-Out with OASDI Wage Base Cap (6.2% up to annual cap)
        wage_cap = OASDI_WAGE_BASE_CAPS.get(self.tax_year, 176100.0)
        if self.box3_social_security_wages > wage_cap + 0.01:
            flags.append(
                f"Box 3 Social Security Wages ({self.box3_social_security_wages}) exceed the {self.tax_year} statutory OASDI cap ({wage_cap})."
            )
        taxable_ss_wages = min(self.box3_social_security_wages, wage_cap)
        expected_ss_tax = round(taxable_ss_wages * 0.062, 2)
        if abs(self.box4_social_security_tax_withheld - expected_ss_tax) > 0.50:
            flags.append(
                f"Box 4 SS Tax ({self.box4_social_security_tax_withheld}) does not tie out to 6.2% of capped Box 3 wages ({expected_ss_tax})."
            )

        # 2. Medicare Tax Tie-Out: 1.45% base + 0.9% Additional Medicare Tax above $200,000 (IRC §3101(b)(2))
        base_medicare = self.box5_medicare_wages_tips * 0.0145
        addl_medicare = max(0.0, self.box5_medicare_wages_tips - ADDITIONAL_MEDICARE_THRESHOLD) * 0.009
        expected_medicare = round(base_medicare + addl_medicare, 2)
        if abs(self.box6_medicare_tax_withheld - expected_medicare) > 0.50:
            flags.append(
                f"Box 6 Medicare Tax ({self.box6_medicare_tax_withheld}) does not tie out to statutory rate ({expected_medicare}, including 0.9% Additional Medicare Tax above $200k if applicable)."
            )

        # 3. Box 1 sanity
        if self.box1_wages_tips_compensation < 0:
            flags.append("Box 1 Wages cannot be negative.")

        self.validation_flags = flags
        return self
