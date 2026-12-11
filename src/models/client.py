from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.core.database import BaseModel

class Client(BaseModel):
    __tablename__ = "clients"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), default="INDIVIDUAL") # 'INDIVIDUAL', 'S_CORP', 'PARTNERSHIP', 'PVT_LTD'
    tax_id_tokenized: Mapped[str] = mapped_column(String(128), nullable=True) # Masked/Tokenized SSN/EIN/PAN
    is_active: Mapped[bool] = mapped_column(default=True)

class Consent(BaseModel):
    """
    Tracks client authorization under US IRC §7216 (Treas. Reg. § 301.7216-3)
    and India DPDP Act 2023 for disclosure to third-party AI/Cloud processors.
    """
    __tablename__ = "consents"

    client_id: Mapped[str] = mapped_column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False) # e.g. 'AI_DOCUMENT_EXTRACTION', 'TAX_PREPARATION'
    authorized_vendor: Mapped[str] = mapped_column(String(100), nullable=False) # e.g. 'AZURE_OPENAI_US', 'AWS_BEDROCK_US'
    valid_from: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    signed_by: Mapped[str] = mapped_column(String(255), nullable=False)
    is_revoked: Mapped[bool] = mapped_column(default=False)
