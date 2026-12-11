import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Integer, Boolean, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from src.core.database import Base


class KnowledgeSourceModel(Base):
    """
    Persistent authoritative knowledge & SOP repository with statutory rank,
    effective dates, versioning, and strict client-confidentiality walls.
    """
    __tablename__ = "knowledge_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)  # None = Global Statutory Corpus
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(10), index=True, nullable=False)  # 'US' or 'IN'
    authority_rank: Mapped[int] = mapped_column(Integer, nullable=False)  # 1=STATUTE, 2=REGULATION, 3=OFFICIAL_GUIDANCE, 4=FIRM_SOP, 5=COMMENTARY
    authority_label: Mapped[str] = mapped_column(String(50), nullable=False)
    citation_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[str] = mapped_column(String(50), default="2025.1")
    effective_date: Mapped[str] = mapped_column(String(20), nullable=False)  # YYYY-MM-DD
    is_client_confidential: Mapped[bool] = mapped_column(Boolean, default=False)
    client_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
