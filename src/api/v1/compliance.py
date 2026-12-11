from fastapi import APIRouter, HTTPException, Query
from typing import List
from src.compliance.deadline_engine import DeterministicDeadlineEngine, ComplianceDeadline

router = APIRouter(prefix="/compliance", tags=["Compliance Calendar Engine"])


@router.get("/calendar", response_model=List[ComplianceDeadline])
def get_compliance_calendar(
    jurisdiction: str = Query("US", pattern="^(US|IN)$"),
    entity_type: str = Query("INDIVIDUAL", description="INDIVIDUAL, S_CORP, C_CORP, PARTNERSHIP, PVT_LTD"),
    tax_year: int = Query(2025),
    has_extension: bool = Query(False),
    fiscal_year_end_month: int = Query(12, ge=1, le=12),
    is_audit_case: bool = Query(False),
    is_transfer_pricing: bool = Query(False),
):
    """
    Computes statutory filing deadlines, weekend & holiday roll adjustments,
    fiscal year-end offsets, statutory code citations, and penalty provisions
    with 100% deterministic code.
    """
    if jurisdiction == "US":
        return DeterministicDeadlineEngine.generate_us_calendar(
            entity_type=entity_type,
            tax_year=tax_year,
            has_extension=has_extension,
            fiscal_year_end_month=fiscal_year_end_month,
        )
    elif jurisdiction == "IN":
        return DeterministicDeadlineEngine.generate_india_calendar(
            entity_type=entity_type,
            assessment_year=tax_year + 1,
            is_audit_case=is_audit_case,
            is_transfer_pricing=is_transfer_pricing,
        )
    else:
        raise HTTPException(status_code=400, detail="Unsupported jurisdiction.")
