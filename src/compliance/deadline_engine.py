from datetime import date, timedelta
from typing import List, Optional, Set
from pydantic import BaseModel


class ComplianceDeadline(BaseModel):
    jurisdiction: str  # 'US' or 'IN'
    entity_type: str
    form_or_obligation: str
    period_year: int
    period_detail: Optional[str] = None  # e.g. 'Q1', 'Apr', 'Annual'
    statutory_due_date: str  # YYYY-MM-DD
    adjusted_due_date: str  # YYYY-MM-DD (after weekend and holiday adjustment)
    extended_due_date: Optional[str] = None
    statutory_authority: str
    penalty_rule: str


def _add_months(year: int, month: int, delta_months: int, day: int = 15) -> date:
    """Calculates a target date N months after (year, month) on the given day."""
    total_month = (year * 12 + (month - 1)) + delta_months
    target_year = total_month // 12
    target_month = (total_month % 12) + 1
    # Handle month-end days safely
    if day == 31 and target_month in (4, 6, 9, 11):
        day = 30
    elif day >= 29 and target_month == 2:
        is_leap = (target_year % 4 == 0 and (target_year % 100 != 0 or target_year % 400 == 0))
        day = 29 if is_leap else 28
    return date(target_year, target_month, day)


class DeterministicDeadlineEngine:
    """
    Pure deterministic rule-based calculation engine for statutory tax, payroll,
    indirect tax, and corporate filing deadlines across US and India jurisdictions.
    Supports:
    - Arbitrary fiscal year-end months (1..12)
    - Weekends AND statutory federal/DC/national holidays (IRC §7503 / General Clauses Act §10)
    - All 12 monthly GST filings, quarterly TDS/941 payroll, MCA ROC, and Transfer Pricing
    """

    @staticmethod
    def get_us_holidays(year: int) -> Set[date]:
        """Returns fixed and observed US federal holidays + DC Emancipation Day (IRC §7503)."""
        holidays: Set[date] = set()
        fixed = [
            date(year, 1, 1),   # New Year's Day
            date(year, 4, 16),  # DC Emancipation Day (affects IRS deadlines nationwide under IRC §7503)
            date(year, 6, 19),  # Juneteenth
            date(year, 7, 4),   # Independence Day
            date(year, 11, 11), # Veterans Day
            date(year, 12, 25), # Christmas Day
        ]
        for h in fixed:
            holidays.add(h)
            if h.weekday() == 5:  # Saturday -> observed Friday
                holidays.add(h - timedelta(days=1))
            elif h.weekday() == 6:  # Sunday -> observed Monday
                holidays.add(h + timedelta(days=1))
        return holidays

    @staticmethod
    def get_india_holidays(year: int) -> Set[date]:
        """Returns compulsory national holidays in India."""
        return {
            date(year, 1, 26),  # Republic Day
            date(year, 8, 15),  # Independence Day
            date(year, 10, 2),  # Gandhi Jayanti
        }

    @classmethod
    def adjust_for_weekend(cls, d: date, jurisdiction: str = "US") -> date:
        """
        Rolls date forward to the next business day if it falls on a Saturday, Sunday,
        or statutory holiday in the specified jurisdiction.
        """
        holidays = cls.get_us_holidays(d.year) if jurisdiction == "US" else cls.get_india_holidays(d.year)
        curr = d
        while curr.weekday() in (5, 6) or curr in holidays:
            curr += timedelta(days=1)
        return curr

    @classmethod
    def generate_us_calendar(
        cls,
        entity_type: str,
        tax_year: int,
        has_extension: bool = False,
        fiscal_year_end_month: int = 12,
    ) -> List[ComplianceDeadline]:
        deadlines: List[ComplianceDeadline] = []
        ent = entity_type.upper()

        if ent in ("INDIVIDUAL", "SOLE_PROP"):
            # Form 1040: 15th day of 4th month after year-end
            orig = _add_months(tax_year, fiscal_year_end_month, 4, 15)
            adj = cls.adjust_for_weekend(orig, "US")
            ext = cls.adjust_for_weekend(_add_months(tax_year, fiscal_year_end_month, 10, 15), "US")
            deadlines.append(ComplianceDeadline(
                jurisdiction="US",
                entity_type=entity_type,
                form_or_obligation="Form 1040 (U.S. Individual Income Tax Return)",
                period_year=tax_year,
                period_detail="Annual",
                statutory_due_date=orig.isoformat(),
                adjusted_due_date=ext.isoformat() if has_extension else adj.isoformat(),
                extended_due_date=ext.isoformat(),
                statutory_authority="IRC §6072(a); IRC §7503",
                penalty_rule="IRC §6651(a)(1) (Failure to File); IRC §6651(a)(2) (Failure to Pay)"
            ))

            # FinCEN Form 114 (FBAR)
            deadlines.append(ComplianceDeadline(
                jurisdiction="US",
                entity_type=entity_type,
                form_or_obligation="FinCEN Form 114 (FBAR Foreign Bank Account Report)",
                period_year=tax_year,
                period_detail="Annual",
                statutory_due_date=orig.isoformat(),
                adjusted_due_date=adj.isoformat(),
                extended_due_date=ext.isoformat(),
                statutory_authority="31 CFR §1010.306(c)",
                penalty_rule="31 U.S.C. §5321(a)(5) statutory civil penalty"
            ))

            # Form 1040-ES Quarterly Estimated Taxes
            q_dates = [
                ("Q1", date(tax_year, 4, 15)),
                ("Q2", date(tax_year, 6, 15)),
                ("Q3", date(tax_year, 9, 15)),
                ("Q4", date(tax_year + 1, 1, 15)),
            ]
            for q_label, q_date in q_dates:
                q_adj = cls.adjust_for_weekend(q_date, "US")
                deadlines.append(ComplianceDeadline(
                    jurisdiction="US",
                    entity_type=entity_type,
                    form_or_obligation=f"Form 1040-ES ({q_label} Estimated Tax)",
                    period_year=tax_year,
                    period_detail=q_label,
                    statutory_due_date=q_date.isoformat(),
                    adjusted_due_date=q_adj.isoformat(),
                    statutory_authority="IRC §6654(c)",
                    penalty_rule="IRC §6654(a) addition to tax for underpayment"
                ))

        elif ent in ("S_CORP", "PARTNERSHIP"):
            # 15th day of 3rd month after fiscal year-end
            form_name = "Form 1120-S (S-Corporation Return)" if ent == "S_CORP" else "Form 1065 (Partnership Return)"
            orig = _add_months(tax_year, fiscal_year_end_month, 3, 15)
            adj = cls.adjust_for_weekend(orig, "US")
            ext = cls.adjust_for_weekend(_add_months(tax_year, fiscal_year_end_month, 9, 15), "US")
            deadlines.append(ComplianceDeadline(
                jurisdiction="US",
                entity_type=entity_type,
                form_or_obligation=form_name,
                period_year=tax_year,
                period_detail=f"Annual (FYE Month {fiscal_year_end_month})",
                statutory_due_date=orig.isoformat(),
                adjusted_due_date=ext.isoformat() if has_extension else adj.isoformat(),
                extended_due_date=ext.isoformat(),
                statutory_authority="IRC §6072(b)",
                penalty_rule="IRC §6699 (S-Corp) / IRC §6698 (Partnership)"
            ))

        elif ent == "C_CORP":
            # 15th day of 4th month after fiscal year-end
            orig = _add_months(tax_year, fiscal_year_end_month, 4, 15)
            adj = cls.adjust_for_weekend(orig, "US")
            ext = cls.adjust_for_weekend(_add_months(tax_year, fiscal_year_end_month, 10, 15), "US")
            deadlines.append(ComplianceDeadline(
                jurisdiction="US",
                entity_type=entity_type,
                form_or_obligation="Form 1120 (U.S. Corporation Income Tax Return)",
                period_year=tax_year,
                period_detail=f"Annual (FYE Month {fiscal_year_end_month})",
                statutory_due_date=orig.isoformat(),
                adjusted_due_date=ext.isoformat() if has_extension else adj.isoformat(),
                extended_due_date=ext.isoformat(),
                statutory_authority="IRC §6072(a)",
                penalty_rule="IRC §6651(a)(1)"
            ))

        # Common Employer / Business Information Returns (W-2, 1099-NEC, Form 941)
        if ent in ("S_CORP", "C_CORP", "PARTNERSHIP", "SOLE_PROP"):
            w2_due = date(tax_year + 1, 1, 31)
            deadlines.append(ComplianceDeadline(
                jurisdiction="US",
                entity_type=entity_type,
                form_or_obligation="Form W-2 & Form 1099-NEC (Recipient & SSA/IRS Filing)",
                period_year=tax_year,
                period_detail="Annual Information Returns",
                statutory_due_date=w2_due.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(w2_due, "US").isoformat(),
                statutory_authority="IRC §6051(a); IRC §6071(c)",
                penalty_rule="IRC §6721 / §6722 tiered per-return penalty"
            ))

            q941_dates = [
                ("Q1", date(tax_year, 4, 30)),
                ("Q2", date(tax_year, 7, 31)),
                ("Q3", date(tax_year, 10, 31)),
                ("Q4", date(tax_year + 1, 1, 31)),
            ]
            for q_lbl, q_dt in q941_dates:
                deadlines.append(ComplianceDeadline(
                    jurisdiction="US",
                    entity_type=entity_type,
                    form_or_obligation=f"Form 941 (Employer's Quarterly Federal Tax Return — {q_lbl})",
                    period_year=tax_year,
                    period_detail=q_lbl,
                    statutory_due_date=q_dt.isoformat(),
                    adjusted_due_date=cls.adjust_for_weekend(q_dt, "US").isoformat(),
                    statutory_authority="IRC §6011; Treas. Reg. §31.6071(a)-1",
                    penalty_rule="IRC §6651 / §6656 Failure to Deposit or File"
                ))

        return deadlines

    @classmethod
    def generate_india_calendar(
        cls,
        entity_type: str,
        assessment_year: int,
        is_audit_case: bool = False,
        is_transfer_pricing: bool = False,
    ) -> List[ComplianceDeadline]:
        deadlines: List[ComplianceDeadline] = []
        fin_year = assessment_year - 1

        # 1. Income Tax Return (ITR) & Audit / Transfer Pricing
        if is_transfer_pricing:
            tp_report = date(assessment_year, 10, 31)
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation="Form 3CEB (Transfer Pricing Accountant's Report)",
                period_year=fin_year,
                period_detail="Annual TP Audit",
                statutory_due_date=tp_report.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(tp_report, "IN").isoformat(),
                statutory_authority="Income-tax Act, 1961 Section 92E",
                penalty_rule="Income-tax Act, 1961 Section 271BA"
            ))
            itr_tp = date(assessment_year, 11, 30)
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation="ITR Filing (Transfer Pricing Assessee u/s 92E)",
                period_year=fin_year,
                period_detail="Annual ITR (TP)",
                statutory_due_date=itr_tp.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(itr_tp, "IN").isoformat(),
                statutory_authority="Income-tax Act, 1961 Section 139(1) Explanation 2(aa)",
                penalty_rule="Income-tax Act, 1961 Section 234F & Section 234A"
            ))
        elif is_audit_case:
            tar_date = cls.adjust_for_weekend(date(assessment_year, 9, 30), "IN")
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation="Tax Audit Report (Form 3CA/3CB-3CD)",
                period_year=fin_year,
                period_detail="Annual Audit",
                statutory_due_date=date(assessment_year, 9, 30).isoformat(),
                adjusted_due_date=tar_date.isoformat(),
                statutory_authority="Income-tax Act, 1961 Section 44AB",
                penalty_rule="Income-tax Act, 1961 Section 271B"
            ))

            itr_date = cls.adjust_for_weekend(date(assessment_year, 10, 31), "IN")
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation="ITR Filing (Audit Case: Company / Partner / Audited Entity)",
                period_year=fin_year,
                period_detail="Annual ITR",
                statutory_due_date=date(assessment_year, 10, 31).isoformat(),
                adjusted_due_date=itr_date.isoformat(),
                statutory_authority="Income-tax Act, 1961 Section 139(1) Explanation 2(a)",
                penalty_rule="Income-tax Act, 1961 Section 234F & Section 234A"
            ))
        else:
            itr_date = cls.adjust_for_weekend(date(assessment_year, 7, 31), "IN")
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation="ITR Filing (Non-Audit Individual / Firm)",
                period_year=fin_year,
                period_detail="Annual ITR",
                statutory_due_date=date(assessment_year, 7, 31).isoformat(),
                adjusted_due_date=itr_date.isoformat(),
                statutory_authority="Income-tax Act, 1961 Section 139(1)",
                penalty_rule="Income-tax Act, 1961 Section 234F & Section 234A"
            ))

        # 2. Advance Tax Schedule (June 15, Sept 15, Dec 15, March 15)
        adv_schedule = [
            ("Q1 (15%)", date(fin_year, 6, 15)),
            ("Q2 (45%)", date(fin_year, 9, 15)),
            ("Q3 (75%)", date(fin_year, 12, 15)),
            ("Q4 (100%)", date(fin_year + 1, 3, 15)),
        ]
        for q_lbl, q_dt in adv_schedule:
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation=f"Advance Tax Installment {q_lbl}",
                period_year=fin_year,
                period_detail=q_lbl,
                statutory_due_date=q_dt.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(q_dt, "IN").isoformat(),
                statutory_authority="Income-tax Act, 1961 Section 208 & Section 211",
                penalty_rule="Income-tax Act, 1961 Section 234B & Section 234C"
            ))

        # 3. All 12 Months of GSTR-1 (11th) & GSTR-3B (20th) for the Indian Financial Year (Apr -> Mar)
        fy_months = [
            ("Apr", fin_year, 5), ("May", fin_year, 6), ("Jun", fin_year, 7),
            ("Jul", fin_year, 8), ("Aug", fin_year, 9), ("Sep", fin_year, 10),
            ("Oct", fin_year, 11), ("Nov", fin_year, 12), ("Dec", fin_year + 1, 1),
            ("Jan", fin_year + 1, 2), ("Feb", fin_year + 1, 3), ("Mar", fin_year + 1, 4),
        ]
        for m_label, due_yr, due_mo in fy_months:
            g1_dt = date(due_yr, due_mo, 11)
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation=f"GSTR-1 (Outward Supplies — {m_label})",
                period_year=fin_year,
                period_detail=m_label,
                statutory_due_date=g1_dt.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(g1_dt, "IN").isoformat(),
                statutory_authority="CGST Act, 2017 Section 37; CGST Rule 59",
                penalty_rule="CGST Act, 2017 Section 47"
            ))
            g3b_dt = date(due_yr, due_mo, 20)
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation=f"GSTR-3B (Monthly Summary Return — {m_label})",
                period_year=fin_year,
                period_detail=m_label,
                statutory_due_date=g3b_dt.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(g3b_dt, "IN").isoformat(),
                statutory_authority="CGST Act, 2017 Section 39; CGST Rule 61",
                penalty_rule="CGST Act, 2017 Section 47 & Section 50"
            ))

        # 4. Quarterly TDS Returns (Form 24Q / 26Q)
        tds_quarters = [
            ("Q1 (Apr-Jun)", date(fin_year, 7, 31)),
            ("Q2 (Jul-Sep)", date(fin_year, 10, 31)),
            ("Q3 (Oct-Dec)", date(fin_year + 1, 1, 31)),
            ("Q4 (Jan-Mar)", date(fin_year + 1, 5, 31)),
        ]
        for q_lbl, q_dt in tds_quarters:
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation=f"TDS Quarterly Statement Form 24Q/26Q ({q_lbl})",
                period_year=fin_year,
                period_detail=q_lbl,
                statutory_due_date=q_dt.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(q_dt, "IN").isoformat(),
                statutory_authority="Income-tax Act, 1961 Section 200(3); Rule 31A",
                penalty_rule="Income-tax Act, 1961 Section 234E & Section 271H"
            ))

        # 5. MCA / ROC Corporate Filings for Pvt Ltd / Companies
        if entity_type.upper() in ("PVT_LTD", "PUBLIC_LTD", "COMPANY", "C_CORP"):
            aoc4 = date(assessment_year, 10, 30)
            mgt7 = date(assessment_year, 11, 29)
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation="MCA Form AOC-4 (Filing of Financial Statements with ROC)",
                period_year=fin_year,
                period_detail="Annual ROC",
                statutory_due_date=aoc4.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(aoc4, "IN").isoformat(),
                statutory_authority="Companies Act, 2013 Section 137",
                penalty_rule="Companies Act, 2013 Section 403 per-day additional fee"
            ))
            deadlines.append(ComplianceDeadline(
                jurisdiction="IN",
                entity_type=entity_type,
                form_or_obligation="MCA Form MGT-7 (Annual Return with ROC)",
                period_year=fin_year,
                period_detail="Annual ROC",
                statutory_due_date=mgt7.isoformat(),
                adjusted_due_date=cls.adjust_for_weekend(mgt7, "IN").isoformat(),
                statutory_authority="Companies Act, 2013 Section 92",
                penalty_rule="Companies Act, 2013 Section 403 per-day additional fee"
            ))

        return deadlines
