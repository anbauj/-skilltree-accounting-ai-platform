import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.core.database import Base
from src.models.tenant import Tenant, User
from src.models.client import Client, Consent
from src.models.document import Document, DocumentExtraction
from src.models.workflow import WorkflowExecution, ReviewQueueItem
from src.models.audit import AuditLog
from src.orchestration.workflow_engine import DocumentIngestionWorkflow

TEST_DB_URL = "sqlite:///:memory:"

@pytest.fixture
def db_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()

def test_full_document_ingestion_lifecycle(db_session):
    # 1. Setup Tenant and Client
    tenant = Tenant(name="Apex CPA Group", jurisdiction="US")
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)

    client = Client(tenant_id=tenant.id, name="Acme Corp", entity_type="S_CORP")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    # 2. Add Document
    doc = Document(
        tenant_id=tenant.id,
        client_id=client.id,
        file_name="W2_JohnDoe_2025.pdf",
        storage_path="s3://cpa-vault/docs/W2_JohnDoe_2025.pdf",
        status="RECEIVED"
    )
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)

    # 3. Attempt processing WITHOUT IRC §7216 Consent -> Must Fail Policy Gate
    wf_failed = DocumentIngestionWorkflow.start(db_session, tenant_id=tenant.id, document_id=doc.id)
    assert wf_failed.status == "FAILED"
    assert "Consent missing" in wf_failed.error_message
    assert doc.status == "FAILED"

    # Verify audit trail recorded failure
    fail_audit = db_session.query(AuditLog).filter(
        AuditLog.tenant_id == tenant.id,
        AuditLog.action == "POLICY_CONSENT_EVALUATED"
    ).first()
    assert fail_audit is not None
    assert fail_audit.payload["has_consent"] is False

    # 4. Record Valid IRC §7216 Consent
    now = datetime.now(timezone.utc)
    consent = Consent(
        tenant_id=tenant.id,
        client_id=client.id,
        purpose="AI_DOCUMENT_EXTRACTION",
        authorized_vendor="AZURE_OPENAI_US",
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=365),
        signed_by="John Doe (Managing Partner)"
    )
    db_session.add(consent)
    db_session.commit()

    # Reset doc status
    doc.status = "RECEIVED"
    db_session.commit()

    # 5. Process Document WITH Consent -> Should pause at Autonomy L1 (Review Queue)
    wf_running = DocumentIngestionWorkflow.start(db_session, tenant_id=tenant.id, document_id=doc.id)
    assert wf_running.status == "WAITING_HUMAN"
    assert wf_running.current_step == "HUMAN_REVIEW_QUEUE"
    assert doc.status == "PENDING_REVIEW"
    assert doc.doc_type == "W-2"

    # 6. Verify Extractions and Deterministic Validation
    extractions = db_session.query(DocumentExtraction).filter(
        DocumentExtraction.document_id == doc.id
    ).all()
    assert len(extractions) == 6
    
    field_dict = {e.field_name: e for e in extractions}
    assert "wages_tips_compensation" in field_dict
    assert field_dict["wages_tips_compensation"].extracted_value == "95400.00"
    
    # Check deterministic validation of Social Security tax calculation (6.2% of 95,400 = 5,914.80)
    ss_tax_ext = field_dict["social_security_tax_withheld"]
    assert ss_tax_ext.validation_status == "PASSED"
    assert "Deterministic match" in ss_tax_ext.validation_notes

    # Check bounding box is preserved
    assert ss_tax_ext.bounding_box is not None
    assert "ymin" in ss_tax_ext.bounding_box

    # 7. Check Review Queue Item
    review_item = db_session.query(ReviewQueueItem).filter(
        ReviewQueueItem.document_id == doc.id,
        ReviewQueueItem.tenant_id == tenant.id
    ).first()
    assert review_item is not None
    assert review_item.status == "PENDING"
    assert review_item.reason == "L1_PREPARER_REVIEW_GATE"

    # 8. Human Reviewer Approves Document with a note
    wf_completed = DocumentIngestionWorkflow.signal_human_decision(
        db=db_session,
        tenant_id=tenant.id,
        workflow_id=wf_running.id,
        decision="APPROVE",
        reviewer_id="reviewer_sarah_cpa",
        notes="All numbers tied out to prior year and payroll summary."
    )

    assert wf_completed.status == "COMPLETED"
    assert wf_completed.current_step == "FINAL_FILING"
    assert doc.status == "APPROVED"
    assert review_item.status == "APPROVED"
    assert review_item.assigned_to == "reviewer_sarah_cpa"

    # 9. Verify Immutable Audit Trail
    audit_logs = db_session.query(AuditLog).filter(
        AuditLog.tenant_id == tenant.id,
        AuditLog.resource_id == doc.id
    ).all()
    actions = [a.action for a in audit_logs]
    assert "DOCUMENT_APPROVED_BY_HUMAN" in actions
