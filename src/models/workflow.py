from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column
from src.core.database import BaseModel

class WorkflowExecution(BaseModel):
    __tablename__ = "workflow_executions"

    workflow_name: Mapped[str] = mapped_column(String(100), nullable=False) # e.g. 'DOCUMENT_INGESTION_AND_EXTRACTION'
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False) # e.g. document_id
    status: Mapped[str] = mapped_column(String(50), default="RUNNING") # 'RUNNING', 'WAITING_HUMAN', 'COMPLETED', 'FAILED'
    current_step: Mapped[str] = mapped_column(String(100), default="POLICY_CHECK")
    state_data: Mapped[dict] = mapped_column(JSON, default=dict) # Checkpointed state payload
    error_message: Mapped[str] = mapped_column(String(1024), nullable=True)

class ReviewQueueItem(BaseModel):
    __tablename__ = "review_queue_items"

    document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflow_executions.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="PENDING") # 'PENDING', 'APPROVED', 'REJECTED', 'OVERRIDDEN'
    reason: Mapped[str] = mapped_column(String(255), default="CONFIDENCE_OR_REGULATORY_GATE")
    assigned_to: Mapped[str] = mapped_column(String(255), nullable=True)
    reviewer_notes: Mapped[str] = mapped_column(String(1024), nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
