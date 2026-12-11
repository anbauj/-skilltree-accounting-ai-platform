from datetime import datetime, timezone
from typing import Dict, Optional
from sqlalchemy.orm import Session
from src.core.security import log_audit_event
from src.core.vault import PIIVault
from src.models.document import Document, DocumentExtraction
from src.models.workflow import WorkflowExecution, ReviewQueueItem
from src.orchestration.activities import DocumentWorkflowActivities


class DocumentIngestionWorkflow:
    """
    Durable, idempotent workflow implementation:
    orchestrates policy evaluation, OCR, classification, prompt-injection defense,
    PII tokenization, LLM extraction, deterministic schema validation,
    human-in-the-loop wait states, and canonical filing.
    """

    @staticmethod
    def start(db: Session, tenant_id: str, document_id: str) -> WorkflowExecution:
        document = db.query(Document).filter(
            Document.id == document_id,
            Document.tenant_id == tenant_id,
        ).first()

        # Idempotency check: if an active WAITING_HUMAN workflow already exists for this document
        # and the document is already PENDING_REVIEW, return the existing execution rather than duplicating!
        existing_wf = (
            db.query(WorkflowExecution)
            .filter(
                WorkflowExecution.tenant_id == tenant_id,
                WorkflowExecution.entity_id == document_id,
                WorkflowExecution.status == "WAITING_HUMAN",
            )
            .first()
        )
        if existing_wf and document and document.status == "PENDING_REVIEW":
            return existing_wf

        execution = WorkflowExecution(
            tenant_id=tenant_id,
            workflow_name="DOCUMENT_INGESTION_AND_EXTRACTION",
            entity_id=document_id,
            status="RUNNING",
            current_step="POLICY_CHECK",
            state_data={},
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)

        if not document:
            execution.status = "FAILED"
            execution.error_message = "Document not found"
            db.commit()
            return execution

        try:
            # 1. Activity: PolicyEngine & Consent Verification
            DocumentWorkflowActivities.policy_check(
                db=db,
                tenant_id=tenant_id,
                client_id=document.client_id,
                document_id=document_id,
            )
            execution.current_step = "OCR_AND_LAYOUT"
            db.commit()

            # 2. Activity: OCR & Layout Parsing
            ocr_result = DocumentWorkflowActivities.ocr_and_layout(db, document)
            document.content_hash = ocr_result.get("content_hash")
            execution.current_step = "CLASSIFY_DOCUMENT"
            db.commit()

            # 3. Activity: Document Classification (P1 Intake & Classification Agent)
            cls_result = DocumentWorkflowActivities.classify_document(
                raw_text=ocr_result["raw_text"],
                file_name=document.file_name,
            )
            execution.current_step = "REDACT_PII"
            db.commit()

            # 4. Activity: Prompt Injection Check & PII Redaction
            redact_result = DocumentWorkflowActivities.redact_pii(ocr_result["raw_text"])
            if not redact_result.get("injection_safe", True):
                log_audit_event(
                    db=db,
                    tenant_id=tenant_id,
                    actor_type="AGENT",
                    actor_id="AI_USE_POLICY_MONITOR",
                    action="PROMPT_INJECTION_FLAGGED",
                    resource_type="DOCUMENT",
                    resource_id=document_id,
                    payload={"patterns": redact_result.get("injection_flags", [])},
                )
            execution.current_step = "MODEL_EXTRACTION"
            db.commit()

            # 5. Activity: Model Extraction (via LLMGateway + Typed Token Mapping)
            raw_extractions = DocumentWorkflowActivities.model_extraction(
                redacted_text=redact_result["redacted_text"],
                token_vault=redact_result["token_vault"],
                tokens_by_type=redact_result.get("tokens_by_type"),
                doc_type=cls_result["doc_type"],
                db=db,
                tenant_id=tenant_id,
            )
            execution.current_step = "DETERMINISTIC_VALIDATION"
            db.commit()

            # 6. Activity: Deterministic Validation (via UnifiedExtractionPipeline)
            validated_extractions = DocumentWorkflowActivities.deterministic_validation(
                extractions=raw_extractions,
                doc_type=cls_result["doc_type"],
                raw_text=ocr_result["raw_text"],
            )

            # Idempotent upsert: remove any stale extractions for this document before inserting fresh rows
            db.query(DocumentExtraction).filter(
                DocumentExtraction.document_id == document_id,
                DocumentExtraction.tenant_id == tenant_id,
            ).delete()

            for item in validated_extractions:
                extraction_record = DocumentExtraction(
                    tenant_id=tenant_id,
                    document_id=document_id,
                    field_name=item["field_name"],
                    extracted_value=item["extracted_value"],
                    is_sensitive=bool(item.get("is_sensitive", False)),
                    confidence=item["confidence"],
                    page_number=item.get("page_number", 1),
                    bounding_box=item.get("bounding_box"),
                    validation_status=item.get("validation_status", "PASSED"),
                    validation_notes=item.get("validation_notes"),
                )
                # Encrypts automatically via the @raw_unredacted_value.setter using PIIVault
                extraction_record.raw_unredacted_value = item.get("raw_unredacted_value")
                db.add(extraction_record)

            document.doc_type = cls_result["doc_type"]
            document.confidence_score = cls_result["confidence"]
            document.status = "PENDING_REVIEW"

            # 7. Pause at Human Gate (Autonomy L1) — idempotent review queue item
            review_item = (
                db.query(ReviewQueueItem)
                .filter(
                    ReviewQueueItem.document_id == document_id,
                    ReviewQueueItem.tenant_id == tenant_id,
                    ReviewQueueItem.status == "PENDING",
                )
                .first()
            )
            if review_item:
                review_item.workflow_id = execution.id
            else:
                review_item = ReviewQueueItem(
                    tenant_id=tenant_id,
                    document_id=document_id,
                    workflow_id=execution.id,
                    status="PENDING",
                    reason="L1_PREPARER_REVIEW_GATE",
                )
                db.add(review_item)

            execution.status = "WAITING_HUMAN"
            execution.current_step = "HUMAN_REVIEW_QUEUE"
            # Encrypt token vault at rest so plaintext PII never sits in workflow state JSON
            execution.state_data = {
                "encrypted_token_vault": PIIVault.encrypt_dict(redact_result["token_vault"]),
                "total_fields": len(validated_extractions),
                "classified_doc_type": cls_result["doc_type"],
            }
            db.commit()
            db.refresh(execution)

            log_audit_event(
                db=db,
                tenant_id=tenant_id,
                actor_type="SYSTEM",
                actor_id="workflow_engine",
                action="WORKFLOW_PAUSED_FOR_HUMAN_REVIEW",
                resource_type="WORKFLOW",
                resource_id=execution.id,
                payload={"document_id": document_id, "review_item_id": review_item.id, "doc_type": cls_result["doc_type"]},
            )

            return execution

        except Exception as e:
            execution.status = "FAILED"
            execution.error_message = str(e)
            document.status = "FAILED"
            db.commit()
            log_audit_event(
                db=db,
                tenant_id=tenant_id,
                actor_type="SYSTEM",
                actor_id="workflow_engine",
                action="WORKFLOW_FAILED",
                resource_type="WORKFLOW",
                resource_id=execution.id,
                payload={"error": str(e)},
            )
            return execution

    @staticmethod
    def signal_human_decision(
        db: Session,
        tenant_id: str,
        workflow_id: str,
        decision: str,  # 'APPROVE', 'REJECT', 'OVERRIDE'
        reviewer_id: str,
        notes: Optional[str] = None,
        overrides: Optional[Dict[str, str]] = None,
    ) -> WorkflowExecution:
        """
        Resumes a paused workflow when a human reviews the extracted artifact.
        Executes the Filing & Naming Agent (P1) upon approval.
        """
        execution = db.query(WorkflowExecution).filter(
            WorkflowExecution.id == workflow_id,
            WorkflowExecution.tenant_id == tenant_id,
        ).first()

        if not execution or execution.status != "WAITING_HUMAN":
            raise ValueError("Workflow not found or not currently waiting for human decision.")

        review_item = db.query(ReviewQueueItem).filter(
            ReviewQueueItem.workflow_id == workflow_id,
            ReviewQueueItem.tenant_id == tenant_id,
        ).first()

        document = db.query(Document).filter(
            Document.id == execution.entity_id,
            Document.tenant_id == tenant_id,
        ).first()

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        if decision in ("APPROVE", "OVERRIDE"):
            if overrides:
                for field_name, new_val in overrides.items():
                    ext = db.query(DocumentExtraction).filter(
                        DocumentExtraction.document_id == document.id,
                        DocumentExtraction.field_name == field_name,
                    ).first()
                    if ext:
                        ext.extracted_value = PIIVault.mask_display(new_val) if ext.is_sensitive else new_val
                        ext.raw_unredacted_value = new_val
                        ext.validation_status = "OVERRIDDEN"
                        ext.validation_notes = f"Overridden by human reviewer {reviewer_id}"

            review_item.status = "APPROVED" if decision == "APPROVE" else "OVERRIDDEN"
            review_item.assigned_to = reviewer_id
            review_item.reviewer_notes = notes
            review_item.reviewed_at = now

            # P1 Filing & Naming Agent: standardize canonical folder & file name
            safe_doc_type = (document.doc_type or "UNCATEGORIZED").replace(" ", "_")
            document.canonical_filing_path = f"/vault/2025/{document.client_id}/{safe_doc_type}/2025_{safe_doc_type}_{document.id[:8]}.pdf"
            document.status = "APPROVED"
            execution.status = "COMPLETED"
            execution.current_step = "FINAL_FILING"

            log_audit_event(
                db=db,
                tenant_id=tenant_id,
                actor_type="USER",
                actor_id=reviewer_id,
                action="DOCUMENT_APPROVED_BY_HUMAN",
                resource_type="DOCUMENT",
                resource_id=document.id,
                payload={
                    "decision": decision,
                    "notes": notes,
                    "overrides": overrides,
                    "canonical_filing_path": document.canonical_filing_path,
                },
            )

        elif decision == "REJECT":
            review_item.status = "REJECTED"
            review_item.assigned_to = reviewer_id
            review_item.reviewer_notes = notes
            review_item.reviewed_at = now

            document.status = "REJECTED"
            execution.status = "FAILED"
            execution.current_step = "REJECTED_BY_HUMAN"

            log_audit_event(
                db=db,
                tenant_id=tenant_id,
                actor_type="USER",
                actor_id=reviewer_id,
                action="DOCUMENT_REJECTED_BY_HUMAN",
                resource_type="DOCUMENT",
                resource_id=document.id,
                payload={"decision": decision, "notes": notes},
            )

        db.commit()
        db.refresh(execution)
        return execution
