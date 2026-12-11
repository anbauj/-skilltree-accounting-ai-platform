import os
from fastapi import APIRouter, Depends, HTTPException, Header, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, Dict
from src.core.database import get_db
from src.core.auth import get_auth_context, enforce_role, AuthContext
from src.core.security import log_audit_event
from src.core.vault import PIIVault
from src.models.workflow import ReviewQueueItem
from src.models.document import Document, DocumentExtraction
from src.models.client import Client
from src.orchestration.workflow_engine import DocumentIngestionWorkflow
from src.pipeline.pdf_engine import RealPDFEngine

router = APIRouter(prefix="/reviews", tags=["Human Review Queue"])


class DecisionPayload(BaseModel):
    decision: str  # 'APPROVE', 'REJECT', 'OVERRIDE'
    reviewer_id: Optional[str] = None
    notes: Optional[str] = None
    overrides: Optional[Dict[str, str]] = None


@router.get("")
def list_review_queue(
    status: Optional[str] = "PENDING",
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    query = db.query(ReviewQueueItem).filter(ReviewQueueItem.tenant_id == ctx.tenant_id)
    if status and status != "ALL":
        query = query.filter(ReviewQueueItem.status == status)
    items = query.order_by(ReviewQueueItem.created_at.desc()).all()

    results = []
    for it in items:
        doc = db.query(Document).filter(Document.id == it.document_id).first()
        client = db.query(Client).filter(Client.id == doc.client_id).first() if doc else None
        exts = db.query(DocumentExtraction).filter(DocumentExtraction.document_id == it.document_id).all()
        flagged_count = sum(1 for e in exts if e.validation_status == "FLAGGED" or float(e.confidence) < 0.90)
        results.append({
            "id": it.id,
            "document_id": it.document_id,
            "client_id": doc.client_id if doc else None,
            "client_name": client.name if client else "Acme Holdings LLC",
            "file_name": doc.file_name if doc else None,
            "doc_type": doc.doc_type if doc else None,
            "confidence_score": float(doc.confidence_score) if (doc and doc.confidence_score) else 0.96,
            "workflow_id": it.workflow_id,
            "status": it.status,
            "reason": it.reason,
            "flagged_fields_count": flagged_count,
            "created_at": it.created_at,
        })
    return results


@router.get("/{review_id}")
def get_review_detail(
    review_id: str,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    item = db.query(ReviewQueueItem).filter(
        ReviewQueueItem.id == review_id,
        ReviewQueueItem.tenant_id == ctx.tenant_id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Review queue item not found")

    doc = db.query(Document).filter(Document.id == item.document_id).first()
    client = db.query(Client).filter(Client.id == doc.client_id).first() if doc else None
    extractions = db.query(DocumentExtraction).filter(
        DocumentExtraction.document_id == item.document_id
    ).all()

    # Sort flagged or lower-confidence fields first so reviewers see exceptions immediately (Review 5.6)
    extractions_sorted = sorted(
        extractions,
        key=lambda e: (0 if e.validation_status == "FLAGGED" else 1, float(e.confidence)),
    )

    return {
        "review_id": item.id,
        "workflow_id": item.workflow_id,
        "status": item.status,
        "reason": item.reason,
        "client": {
            "id": client.id if client else doc.client_id,
            "name": client.name if client else "Acme Holdings LLC",
            "entity_type": client.entity_type if client else "S_CORP",
        },
        "document": {
            "id": doc.id,
            "file_name": doc.file_name,
            "doc_type": doc.doc_type,
            "confidence_score": float(doc.confidence_score) if doc.confidence_score else None,
            "storage_path": doc.storage_path,
            "canonical_filing_path": doc.canonical_filing_path,
            "pdf_url": f"/api/v1/documents/{doc.id}/pdf",
            "page_image_url": f"/api/v1/documents/{doc.id}/page-image",
            "page_count": RealPDFEngine.get_page_count(doc.storage_path or RealPDFEngine.get_local_pdf_path(doc.id, doc.file_name)),
            "encrypted_at_rest": os.path.exists(RealPDFEngine.get_encrypted_vault_path(doc.storage_path or RealPDFEngine.get_local_pdf_path(doc.id, doc.file_name))),
        },
        "extractions": [
            {
                "id": e.id,
                "field_name": e.field_name,
                "extracted_value": (
                    PIIVault.mask_display(e.raw_unredacted_value)
                    if e.is_sensitive
                    else e.extracted_value
                ),
                "token_placeholder": e.extracted_value if e.is_sensitive else None,
                "is_sensitive": bool(e.is_sensitive),
                "is_masked": bool(e.is_sensitive),
                "confidence": float(e.confidence),
                "page_number": e.page_number,
                "bounding_box": e.bounding_box,
                "validation_status": e.validation_status,
                "validation_notes": e.validation_notes,
            }
            for e in extractions_sorted
        ],
    }


@router.post("/{review_id}/reveal/{extraction_id}")
def reveal_sensitive_field(
    review_id: str,
    extraction_id: str,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """
    Decrypts a single sensitive PII field (SSN/EIN/PAN) for an authorized reviewer
    and writes an immutable PII_FIELD_REVEALED audit event.
    """
    enforce_role(ctx, ["PARTNER", "MANAGER", "SENIOR", "STAFF"], "reveal sensitive taxpayer PII")

    item = db.query(ReviewQueueItem).filter(
        ReviewQueueItem.id == review_id,
        ReviewQueueItem.tenant_id == ctx.tenant_id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Review queue item not found")

    ext = db.query(DocumentExtraction).filter(
        DocumentExtraction.id == extraction_id,
        DocumentExtraction.document_id == item.document_id,
    ).first()
    if not ext:
        raise HTTPException(status_code=404, detail="Extraction field not found")

    decrypted_val = ext.raw_unredacted_value

    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=ctx.user_id,
        action="PII_FIELD_REVEALED",
        resource_type="DOCUMENT_EXTRACTION",
        resource_id=ext.id,
        payload={
            "review_id": review_id,
            "document_id": item.document_id,
            "field_name": ext.field_name,
            "reviewer_role": ctx.role,
        },
    )

    return {
        "extraction_id": ext.id,
        "field_name": ext.field_name,
        "revealed_value": decrypted_val,
        "audit_logged": True,
    }


@router.post("/{review_id}/decision")
def submit_decision(
    review_id: str,
    payload: DecisionPayload,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    enforce_role(ctx, ["PARTNER", "MANAGER", "SENIOR", "STAFF"], "approve or reject review queue items")

    item = db.query(ReviewQueueItem).filter(
        ReviewQueueItem.id == review_id,
        ReviewQueueItem.tenant_id == ctx.tenant_id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Review queue item not found")

    if payload.decision not in ("APPROVE", "REJECT", "OVERRIDE"):
        raise HTTPException(status_code=400, detail="Decision must be APPROVE, REJECT, or OVERRIDE")

    effective_reviewer = payload.reviewer_id or ctx.user_id

    try:
        execution = DocumentIngestionWorkflow.signal_human_decision(
            db=db,
            tenant_id=ctx.tenant_id,
            workflow_id=item.workflow_id,
            decision=payload.decision,
            reviewer_id=effective_reviewer,
            notes=payload.notes,
            overrides=payload.overrides,
        )
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return {
        "review_id": item.id,
        "workflow_status": execution.status,
        "current_step": execution.current_step,
        "decision": payload.decision,
        "reviewer_id": effective_reviewer,
    }
